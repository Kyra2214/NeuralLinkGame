package com.neurallinkgame.app

import android.content.Context
import android.net.Uri
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import kotlinx.coroutines.Dispatchers
import java.io.File
import java.util.UUID
import kotlinx.coroutines.withContext
import org.json.JSONObject

/**
 * Ponte Kotlin -> núcleo Python (fachada `neural_link_game.service`, API v1).
 *
 * Toda chamada troca apenas texto JSON e roda fora da thread principal. O estado dos
 * experimentos vive no Python e em disco (checkpoints); se o processo for encerrado,
 * `experiments.resume` retoma do último ponto íntegro.
 */
class CoreBridge(context: Context) {
    private val appContext = context.applicationContext
    private val projectRoot: String = context.filesDir.resolve("nlg-project").apply { mkdirs() }.absolutePath
    private val entry by lazy {
        if (!Python.isStarted()) Python.start(AndroidPlatform(context.applicationContext))
        Python.getInstance().getModule("neural_link_game.service.android_entry")
    }

    /** Envia `{"method": ..., "params": {...}}` e devolve o objeto de resposta (`ok`/`result`/`error`). */
    suspend fun call(method: String, params: JSONObject = JSONObject()): JSONObject =
        withContext(Dispatchers.Default) {
            val request = JSONObject().put("method", method).put("params", params)
            JSONObject(entry.callAttr("handle_json", projectRoot, request.toString()).toString())
        }

    /**
     * Copia um NLGBundle escolhido pelo Storage Access Framework para inbox/ e o importa
     * somente depois da verificação de integridade. O núcleo continua limitado a inbox/.
     */
    suspend fun importBundle(source: Uri): JSONObject = withContext(Dispatchers.IO) {
        val inbox = File(projectRoot, "inbox").apply { mkdirs() }
        val fileName = "incoming-${UUID.randomUUID()}.nlgbundle"
        val target = File(inbox, fileName)
        try {
            val input = contextResolver().openInputStream(source)
                ?: error("Não foi possível abrir o arquivo selecionado.")
            input.use { stream -> target.outputStream().use { output -> stream.copyTo(output) } }
            val verified = call("bundles.verify", JSONObject().put("file_name", fileName))
            if (!verified.optBoolean("ok")) {
                val message = verified.optJSONObject("error")?.optString("message")
                error(message ?: "O pacote não passou na verificação.")
            }
            val imported = call("bundles.import", JSONObject().put("file_name", fileName))
            if (!imported.optBoolean("ok")) {
                val message = imported.optJSONObject("error")?.optString("message")
                error(message ?: "Não foi possível importar o pacote.")
            }
            imported
        } finally {
            target.delete()
        }
    }

    /**
     * Gera o pacote no diretório privado exports/ e transmite seus bytes ao destino SAF.
     */
    suspend fun exportBundle(destination: Uri, includeProjectData: Boolean = true): JSONObject =
        withContext(Dispatchers.IO) {
            val fileName = "export-${UUID.randomUUID()}.nlgbundle"
            val exported = call(
                "bundles.export",
                JSONObject().put("file_name", fileName).put("include_project_data", includeProjectData),
            )
            if (!exported.optBoolean("ok")) {
                val message = exported.optJSONObject("error")?.optString("message")
                error(message ?: "Não foi possível preparar a exportação.")
            }
            val relative = exported.getJSONObject("result").getString("relative_path")
            val root = File(projectRoot).canonicalFile
            val bundle = File(root, relative).canonicalFile
            require(bundle.path.startsWith(root.path + File.separator)) {
                "O caminho do pacote exportado saiu do diretório privado."
            }
            val output = contextResolver().openOutputStream(destination)
                ?: error("Não foi possível gravar no destino escolhido.")
            output.use { stream -> bundle.inputStream().use { it.copyTo(stream) } }
            exported
        }

    fun mobileExecutionBudget(profileId: String): JSONObject =
        MobileResourceProfiles.toExecutionBudget(appContext, profileId)

    private fun contextResolver() = appContext.contentResolver
}

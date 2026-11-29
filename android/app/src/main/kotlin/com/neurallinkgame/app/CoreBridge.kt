package com.neurallinkgame.app

import android.content.Context
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import kotlinx.coroutines.Dispatchers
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
}

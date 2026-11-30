package com.neurallinkgame.app

import org.json.JSONObject

/** API tipada sobre a ponte JSON. Cada método devolve `Result`: erros do núcleo viram `CoreException`. */
class NlgRepository(private val bridge: CoreBridge) {
    private suspend fun request(method: String, params: JSONObject = JSONObject()): Result<JSONObject> =
        runCatching {
            val response = bridge.call(method, params)
            if (!response.optBoolean("ok")) {
                val error = response.optJSONObject("error")
                throw CoreException(error?.optString("type") ?: "Error", error?.optString("message") ?: "Erro desconhecido.")
            }
            response.getJSONObject("result")
        }

    suspend fun gallery() = request("phases.gallery", JSONObject().put("include_invalid", true)).mapCatching(::parsePhaseGallery)

    suspend fun phasePreview(phaseId: String) =
        request("phases.get", JSONObject().put("phase_id", phaseId)).mapCatching(::parsePhasePreview)

    suspend fun phaseIssues(phaseId: String) =
        request("phases.validate", JSONObject().put("phase_id", phaseId)).mapCatching(::parsePhaseIssues)

    /** Cria e salva a fase desenhada na grade; o núcleo valida e escolhe o identificador. */
    suspend fun createGridPhase(draft: com.neurallinkgame.app.editor.EditorDraft) =
        request("phases.create_from_grid", draft.toParams()).mapCatching(::parseGridSave)

    suspend fun experiments() = request("experiments.list").mapCatching(::parseExperimentList)

    suspend fun status(id: String) =
        request("experiments.status", JSONObject().put("experiment_id", id)).mapCatching(::parseExperimentState)

    suspend fun history(id: String) =
        request("experiments.history", JSONObject().put("experiment_id", id)).mapCatching(::parseHistory)

    suspend fun create(id: String, phaseId: String, name: String, populationSize: Int, seed: Int, maxSteps: Int) =
        request(
            "experiments.create",
            JSONObject().put("experiment_id", id).put("phase_id", phaseId).put("name", name)
                .put("population_size", populationSize).put("seed", seed)
                .put("max_steps_per_episode", maxSteps),
        ).mapCatching(::parseExperimentState)

    /** Uma geração por chamada; pode levar de segundos a minutos. */
    suspend fun runGeneration(id: String) =
        request("experiments.run_generation", JSONObject().put("experiment_id", id)).mapCatching(::parseExperimentState)

    suspend fun resume(id: String) =
        request("experiments.resume", JSONObject().put("experiment_id", id)).mapCatching(::parseExperimentState)

    suspend fun finish(id: String) =
        request("experiments.finish", JSONObject().put("experiment_id", id)).map { Unit }
}

package com.neurallinkgame.app

import android.net.Uri
import org.json.JSONArray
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

    suspend fun elementCatalog(category: String? = null) =
        request("elements.catalog", JSONObject().also { if (!category.isNullOrBlank()) it.put("category", category) })
            .mapCatching(::parseElementCatalog)

    suspend fun gallery() = request("phases.gallery", JSONObject().put("include_invalid", true)).mapCatching(::parsePhaseGallery)

    suspend fun phasePreview(phaseId: String) =
        request("phases.get", JSONObject().put("phase_id", phaseId)).mapCatching(::parsePhasePreview)

    suspend fun phaseDraft(phaseId: String) =
        request("phases.get", JSONObject().put("phase_id", phaseId)).mapCatching(::parsePhaseDraft)

    suspend fun phaseIssues(phaseId: String) =
        request("phases.validate", JSONObject().put("phase_id", phaseId)).mapCatching(::parsePhaseIssues)
    suspend fun startPhaseTest(draft: com.neurallinkgame.app.editor.EditorDraft) =
        request("phases.test.start", JSONObject().put("draft", draft.toParams())).mapCatching(::parsePhaseTest)

    suspend fun movePhaseTest(sessionId: String, dx: Double, dy: Double) =
        request(
            "phases.test.move",
            JSONObject().put("session_id", sessionId).put("dx", dx).put("dy", dy),
        ).mapCatching(::parsePhaseTest)

    suspend fun stepPhaseTest(sessionId: String, count: Int = 1) =
        request(
            "phases.test.step",
            JSONObject().put("session_id", sessionId).put("count", count),
        ).mapCatching(::parsePhaseTest)

    suspend fun restartPhaseTest(sessionId: String) =
        request("phases.test.restart", JSONObject().put("session_id", sessionId)).mapCatching(::parsePhaseTest)

    suspend fun inspectPhaseTest(sessionId: String, entityId: String) =
        request(
            "phases.test.inspect",
            JSONObject().put("session_id", sessionId).put("entity_id", entityId),
        ).mapCatching(::parsePhaseTest)

    suspend fun stopPhaseTest(sessionId: String) =
        request("phases.test.stop", JSONObject().put("session_id", sessionId)).map { Unit }


    /** Cria uma fase nova ou atualiza a identidade/revisão de uma fase reaberta no editor de grade. */
    suspend fun createGridPhase(draft: com.neurallinkgame.app.editor.EditorDraft) =
        request("phases.create_from_grid", draft.toParams()).mapCatching(::parseGridSave)

    suspend fun prefabs() = request("prefabs.list").mapCatching(::parsePrefabList)

    suspend fun prefab(prefabId: String) =
        request("prefabs.get", JSONObject().put("prefab_id", prefabId))

    suspend fun savePrefab(
        name: String,
        draft: com.neurallinkgame.app.editor.EditorDraft,
        indices: Set<Int>,
    ): Result<PrefabSummary> {
        if (indices.isEmpty()) {
            return Result.failure(IllegalArgumentException("Selecione ao menos um bloco para salvar o modelo."))
        }
        val draftParams = draft.toParams()
        val allBlocks = draftParams.getJSONArray("blocks")
        val selectedIndices = indices.sorted()
        if (selectedIndices.size < 1 || selectedIndices.any { it !in 0 until allBlocks.length() }) {
            return Result.failure(IllegalArgumentException("A seleção contém blocos inexistentes."))
        }
        val selectedSet = selectedIndices.toSet()
        val selectedPosition = selectedIndices.withIndex().associate { it.value to it.index }
        val selectedBlocks = JSONArray()
        selectedIndices.forEach { index ->
            val block = JSONObject(allBlocks.getJSONObject(index).toString())
            if (block.optString("type") == "teleporter") {
                val properties = block.optJSONObject("properties") ?: JSONObject()
                val targetId = properties.optString("target_entity_id")
                if (targetId.isNotBlank()) {
                    val targetIndex = targetId.removePrefix("block-").toIntOrNull()?.minus(1)
                    if (targetIndex == null || targetIndex !in selectedSet) {
                        return Result.failure(
                            IllegalArgumentException("Inclua os dois teletransportadores vinculados ao salvar o modelo."),
                        )
                    }
                    val firstPosition = selectedPosition.getValue(index)
                    val secondPosition = selectedPosition.getValue(targetIndex)
                    val pairId = "prefab-pair-" + minOf(firstPosition, secondPosition) +
                        "-" + maxOf(firstPosition, secondPosition)
                    properties.remove("target_entity_id")
                    properties.put("pair_id", pairId)
                    block.put("properties", properties)
                }
            }
            selectedBlocks.put(block)
        }
        val params = JSONObject()
            .put("name", name)
            .put("cols", draft.cols)
            .put("rows", draft.rows)
            .put("layers", draftParams.getJSONArray("layers"))
            .put("blocks", selectedBlocks)
        return request("prefabs.save", params).mapCatching { result ->
            PrefabSummary(
                prefabId = result.getString("prefab_id"),
                name = result.getString("name"),
                blockCount = result.getInt("block_count"),
                cols = draft.cols,
                rows = draft.rows,
            )
        }
    }

    suspend fun deletePrefab(prefabId: String) =
        request("prefabs.delete", JSONObject().put("prefab_id", prefabId)).map { Unit }

    suspend fun experiments() = request("experiments.list").mapCatching(::parseExperimentList)

    suspend fun status(id: String) =
        request("experiments.status", JSONObject().put("experiment_id", id)).mapCatching(::parseExperimentState)

    suspend fun history(id: String) =
        request("experiments.history", JSONObject().put("experiment_id", id)).mapCatching(::parseHistory)

    /** Indicadores de aprendizado entre gerações (somente leitura, sobre o que já foi gravado). */
    suspend fun learning(id: String) =
        request("experiments.learning", JSONObject().put("experiment_id", id)).mapCatching(::parseLearning)

    // Observabilidade do laboratório (somente leitura; ainda sem tela, Fase 24).
    private fun member(id: String, generation: Int, memberId: String) = JSONObject()
        .put("experiment_id", id).put("generation", generation).put("member_id", memberId)

    suspend fun members(id: String) =
        request("experiments.members", JSONObject().put("experiment_id", id)).mapCatching(::parseGenerationMembers)

    suspend fun neuralActivity(id: String, generation: Int, memberId: String, limit: Int = 200) =
        request("experiments.neural_activity", member(id, generation, memberId).put("limit", limit))
            .mapCatching(::parseNeuralActivity)

    suspend fun observations(id: String, generation: Int, memberId: String, limit: Int = 200) =
        request("experiments.observations", member(id, generation, memberId).put("limit", limit))
            .mapCatching(::parseEpisodeObservations)

    suspend fun compare(ids: List<String>) =
        request("experiments.compare", JSONObject().put("experiment_ids", JSONArray(ids))).mapCatching(::parseExperimentComparison)

    suspend fun trajectory(id: String, generation: Int, memberId: String, limit: Int = 500) =
        request("experiments.trajectory", member(id, generation, memberId).put("limit", limit)).mapCatching(::parseTrajectory)

    suspend fun weightChanges(id: String) =
        request("experiments.weight_changes", JSONObject().put("experiment_id", id)).mapCatching(::parseWeightChanges)

    suspend fun provenance(id: String) =
        request("experiments.provenance", JSONObject().put("experiment_id", id)).mapCatching(::parseProvenance)

    suspend fun replaySpec(id: String, generation: Int, memberId: String) =
        request("experiments.replay_spec", member(id, generation, memberId)).mapCatching(::parseReplaySpec)

    suspend fun replay(id: String, generation: Int, memberId: String) =
        request("experiments.replay", member(id, generation, memberId)).mapCatching(::parseReplayOutcome)

    suspend fun create(
        id: String, phaseId: String, name: String, populationSize: Int, seed: Int, maxSteps: Int,
        chatDecision: Boolean, lifeMaxSteps: Int, lifeMinimumScore: Int, resourceProfile: String,
        durationMode: String = "global_steps", durationLimit: Int? = 10000, completionTarget: Int? = null,
    ) : Result<ExperimentState> {
        val budget = bridge.mobileExecutionBudget(resourceProfile)
        val maximumPopulation = budget.getInt("max_population_size")
        if (populationSize > maximumPopulation) {
            return Result.failure(
                IllegalArgumentException(
                    "O perfil móvel efetivo permite até $maximumPopulation indivíduos. Reduza a população ou escolha outro perfil.",
                ),
            )
        }
        return request(
            "experiments.create",
            JSONObject().put("experiment_id", id).put("phase_id", phaseId).put("name", name)
                .put("population_size", populationSize).put("seed", seed)
                .put("max_steps_per_episode", maxSteps).put("chat_decision", chatDecision)
                .put("life_policy", JSONObject().put("max_steps", lifeMaxSteps).put("minimum_score", lifeMinimumScore))
                .put("duration", JSONObject().put("mode", durationMode)
                    .put("limit", durationLimit).put("completion_target", completionTarget))
                .put("budget", budget),
        ).mapCatching(::parseExperimentState)
    }

    /** Uma geração por chamada; pode levar de segundos a minutos. */
    suspend fun runGeneration(id: String) =
        request("experiments.run_generation", JSONObject().put("experiment_id", id)).mapCatching(::parseExperimentState)

    /** Avança a geração ao vivo `steps` rodadas (1 = rodada a rodada) e devolve o quadro. */
    suspend fun liveStep(id: String, steps: Int) =
        request("experiments.live_step", JSONObject().put("experiment_id", id).put("steps", steps))
            .mapCatching(::parseLiveFrame)

    /** Quadro completo da geração ao vivo em andamento (`live = false` se não houver). */
    suspend fun liveFrame(id: String) =
        request("experiments.live_frame", JSONObject().put("experiment_id", id)).mapCatching(::parseLiveFrame)

    /** Descarta a geração ao vivo e volta ao início dela. */
    suspend fun liveAbort(id: String) =
        request("experiments.live_abort", JSONObject().put("experiment_id", id)).map { Unit }

    suspend fun resume(id: String) =
        request("experiments.resume", JSONObject().put("experiment_id", id)).mapCatching(::parseExperimentState)

    suspend fun finish(id: String) =
        request("experiments.finish", JSONObject().put("experiment_id", id)).map { Unit }

    /** Exporta fases/experimentos para exports/<file_name> dentro do diretório privado. */
    suspend fun exportBundle(fileName: String, includeProjectData: Boolean = true) =
        request(
            "bundles.export",
            JSONObject().put("file_name", fileName).put("include_project_data", includeProjectData),
        )

    /** Verifica um pacote já copiado para inbox/ sem importar ou sobrescrever dados. */
    suspend fun verifyBundle(fileName: String) =
        request("bundles.verify", JSONObject().put("file_name", fileName))

    /** Importa um pacote previamente verificado, recusando colisões de arquivos. */
    suspend fun importBundle(fileName: String) =
        request("bundles.import", JSONObject().put("file_name", fileName))

    /** Transfere e importa um bundle selecionado pelo Storage Access Framework. */
    suspend fun importBundle(source: Uri): Result<JSONObject> = runCatching {
        bridge.importBundle(source).also { response ->
            if (!response.optBoolean("ok")) {
                val error = response.optJSONObject("error")
                throw CoreException(
                    error?.optString("type") ?: "ImportError",
                    error?.optString("message") ?: "Não foi possível importar o pacote.",
                )
            }
        }
    }

    /** Exporta o projeto para o destino selecionado pelo Storage Access Framework. */
    suspend fun exportBundle(destination: Uri): Result<JSONObject> = runCatching {
        bridge.exportBundle(destination).also { response ->
            if (!response.optBoolean("ok")) {
                val error = response.optJSONObject("error")
                throw CoreException(
                    error?.optString("type") ?: "ExportError",
                    error?.optString("message") ?: "Não foi possível exportar o pacote.",
                )
            }
        }
    }

    /** Remove apenas o experimento selecionado e os dados exclusivos dele. */
    suspend fun deleteExperiment(id: String) =
        request("experiments.delete", JSONObject().put("experiment_id", id)).map { Unit }
}

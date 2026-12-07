package com.neurallinkgame.app

import org.json.JSONArray
import org.json.JSONObject

/** Erro estruturado devolvido pela fachada do núcleo (`{"ok": false, "error": {...}}`). */
class CoreException(val type: String, message: String) : Exception(message)

data class PhaseEntry(
    val phaseId: String, val name: String, val revision: Int,
    val entityCount: Int, val objectiveCount: Int, val valid: Boolean, val error: String?,
)

data class PhaseEntityView(val id: String, val type: String, val x: Float, val y: Float, val color: String?)

data class PhasePreview(
    val phaseId: String, val name: String, val revision: Int,
    val worldWidth: Float, val worldHeight: Float, val entities: List<PhaseEntityView>,
    val editableInGrid: Boolean = false,
)

data class GridSaveResult(val phaseId: String, val reachable: Boolean)

data class PrefabSummary(
    val prefabId: String, val name: String, val blockCount: Int,
    val cols: Int, val rows: Int,
)
data class PhaseTestEntity(
    val id: String,
    val type: String,
    val x: Double,
    val y: Double,
    val rotationRadians: Double,
    val enabled: Boolean,
    val state: String?,
    val components: List<String>,
    val radius: Double?,
    val width: Double?,
    val height: Double?,
)

data class PhaseTestUi(
    val sessionId: String,
    val phaseId: String,
    val revision: Int,
    val worldWidth: Double,
    val worldHeight: Double,
    val tick: Int,
    val phaseState: String,
    val agentEntityId: String,
    val agentX: Double,
    val agentY: Double,
    val objectives: Map<String, String>,
    val entities: List<PhaseTestEntity>,
    val selectedEntity: PhaseTestEntity? = null,
)

private fun parsePhaseTestEntity(item: JSONObject): PhaseTestEntity {
    val components = item.optJSONArray("components") ?: JSONArray()
    return PhaseTestEntity(
        id = item.getString("entity_id"),
        type = item.getString("entity_type"),
        x = item.optDouble("x"),
        y = item.optDouble("y"),
        rotationRadians = item.optDouble("rotation_radians"),
        enabled = item.optBoolean("enabled", true),
        state = item.optString("state").takeIf { it.isNotBlank() && it != "null" },
        components = List(components.length()) { components.getString(it) },
        radius = if (!item.isNull("radius")) item.optDouble("radius") else null,
        width = if (!item.isNull("width")) item.optDouble("width") else null,
        height = if (!item.isNull("height")) item.optDouble("height") else null,
    )
}

fun parsePhaseTest(result: JSONObject): PhaseTestUi {
    val entities = result.optJSONArray("entities") ?: JSONArray()
    val objectivesJson = result.optJSONObject("objectives") ?: JSONObject()
    val objectives = buildMap {
        val keys = objectivesJson.keys()
        while (keys.hasNext()) {
            val key = keys.next()
            put(key, objectivesJson.optString(key))
        }
    }
    return PhaseTestUi(
        sessionId = result.getString("session_id"),
        phaseId = result.getString("phase_id"),
        revision = result.optInt("revision", 1),
        worldWidth = result.optDouble("world_width"),
        worldHeight = result.optDouble("world_height"),
        tick = result.optInt("tick"),
        phaseState = result.optString("phase_state", "running"),
        agentEntityId = result.getString("agent_entity_id"),
        agentX = result.optDouble("agent_x"),
        agentY = result.optDouble("agent_y"),
        objectives = objectives,
        entities = List(entities.length()) { parsePhaseTestEntity(entities.getJSONObject(it)) },
        selectedEntity = result.optJSONObject("selected_entity")?.let(::parsePhaseTestEntity),
    )
}


fun parsePrefabList(result: JSONObject): List<PrefabSummary> {
    val items = result.optJSONArray("prefabs") ?: JSONArray()
    return List(items.length()) { index ->
        val item = items.getJSONObject(index)
        PrefabSummary(
            prefabId = item.getString("prefab_id"),
            name = item.getString("name"),
            blockCount = item.optInt("block_count"),
            cols = item.optInt("cols"),
            rows = item.optInt("rows"),
        )
    }
}

data class PhaseIssue(val severity: String, val message: String)

/** Definições remotas do catálogo de domínio, sem duplicar contratos no editor. */
data class ElementPropertySpec(
    val key: String, val valueType: String, val required: Boolean,
    val hasDefault: Boolean, val defaultJson: String?, val minimum: Double?,
    val choices: List<String>,
)

data class ElementDefinitionInfo(
    val entityType: String, val label: String, val category: String,
    val shape: String, val previewColor: String, val supportsRotation: Boolean,
    val properties: List<ElementPropertySpec>,
)

fun parseElementCatalog(result: JSONObject): List<ElementDefinitionInfo> {
    val items = result.optJSONArray("elements") ?: return emptyList()
    return List(items.length()) { index ->
        val item = items.getJSONObject(index)
        val properties = item.optJSONArray("properties") ?: JSONArray()
        ElementDefinitionInfo(
            entityType = item.getString("entity_type"),
            label = item.getString("label"),
            category = item.getString("category"),
            shape = item.getString("shape"),
            previewColor = item.getString("preview_color"),
            supportsRotation = item.optBoolean("supports_rotation", true),
            properties = List(properties.length()) { propertyIndex ->
                val property = properties.getJSONObject(propertyIndex)
                val hasDefault = property.optBoolean("has_default", false)
                val choices = property.optJSONArray("choices") ?: JSONArray()
                ElementPropertySpec(
                    key = property.getString("key"),
                    valueType = property.getString("value_type"),
                    required = property.optBoolean("required", false),
                    hasDefault = hasDefault,
                    defaultJson = if (hasDefault && !property.isNull("default")) {
                        property.get("default").toString()
                    } else null,
                    minimum = if (property.has("minimum") && !property.isNull("minimum")) {
                        property.getDouble("minimum")
                    } else null,
                    choices = List(choices.length()) { choices.getString(it) },
                )
            },
        )
    }
}

data class ExperimentSummary(val id: String, val name: String, val status: String, val latestGeneration: Int)

data class PopulationInfo(
    val size: Int, val active: Int, val completed: Int, val failed: Int,
    val eliminated: Int, val timeout: Int, val dead: Int,
)

data class CycleSummary(
    val generation: Int, val bestScore: Double, val meanScore: Double, val worstScore: Double,
    val completionRate: Double, val survivalRate: Double, val eliminated: Int,
    val diversity: Double, val stagnant: Boolean, val stopReason: String?, val budgetExceeded: Boolean,
)

/** Política de vida do núcleo: limite de passos por vida e piso de pontuação. */
data class LifePolicyInfo(val maxSteps: Int, val minimumScore: Int)
data class ExperimentDurationInfo(val mode: String, val limit: Int?, val completionTarget: Int?)

data class ExperimentState(
    val id: String, val phaseId: String?, val active: Boolean, val generation: Int,
    val generationsRun: Int, val population: PopulationInfo?, val lastCycle: CycleSummary?,
    val status: String?,
    /** Há uma geração ao vivo em andamento no núcleo (pode ser retomada na tela ao vivo). */
    val live: Boolean = false,
    /** Decisão por chat ligada (3 entradas e 1 saída a mais na rede); vem do núcleo, não do app. */
    val chatDecision: Boolean = false,
    /** Política de vida em uso; `null` em experimentos antigos, que usam os padrões do núcleo ao retomar. */
    val lifePolicy: LifePolicyInfo? = null,
    val duration: ExperimentDurationInfo? = null,
)

data class History(
    val generations: List<Int>, val bestScore: List<Float>, val meanScore: List<Float>,
    val completionRate: List<Float>, val survivalRate: List<Float>, val diversity: List<Float>,
    val newDiscoveries: List<Float>, val knownDiscoveries: List<Float>,
) {
    val isEmpty: Boolean get() = generations.isEmpty()
}

private fun JSONObject.optStringOrNull(key: String): String? =
    if (isNull(key) || !has(key)) null else getString(key)

private fun JSONArray?.floats(): List<Float> =
    if (this == null) emptyList() else List(length()) { getDouble(it).toFloat() }

private fun JSONArray?.ints(): List<Int> =
    if (this == null) emptyList() else List(length()) { getInt(it) }

fun parsePhaseGallery(result: JSONObject): List<PhaseEntry> {
    val entries = result.getJSONArray("entries")
    return List(entries.length()) {
        val item = entries.getJSONObject(it)
        PhaseEntry(
            item.getString("phase_id"), item.optString("name", item.getString("phase_id")),
            item.optInt("revision", 1), item.optInt("entity_count"), item.optInt("objective_count"),
            item.optBoolean("valid", true), item.optStringOrNull("error"),
        )
    }
}

/** `phases.get` devolve o documento como texto JSON com envelope `{kind, schema_version, payload}`. */
fun parsePhasePreview(result: JSONObject): PhasePreview {
    val payload = JSONObject(result.getString("document")).getJSONObject("payload")
    val size = payload.getJSONObject("size")
    val cellWidth = size.optDouble("cell_width", 1.0).toFloat()
    val cellHeight = size.optDouble("cell_height", 1.0).toFloat()
    val entities = payload.optJSONArray("entities") ?: JSONArray()
    return PhasePreview(
        phaseId = payload.getString("phase_id"),
        name = payload.optString("name", payload.getString("phase_id")),
        revision = payload.optInt("revision", 1),
        worldWidth = size.getInt("width_cells") * cellWidth,
        worldHeight = size.getInt("height_cells") * cellHeight,
        entities = List(entities.length()) {
            val entity = entities.getJSONObject(it)
            val position = entity.getJSONObject("transform").getJSONObject("position")
            PhaseEntityView(
                entity.getString("entity_id"), entity.getString("entity_type"),
                position.getDouble("x").toFloat(), position.getDouble("y").toFloat(),
                entity.optJSONObject("properties")?.optStringOrNull("color"),
            )
        },
        editableInGrid = payload.optJSONObject("metadata")?.optJSONObject("grid_editor") != null,
    )
}

fun parseGridSave(result: JSONObject): GridSaveResult =
    GridSaveResult(result.getString("phase_id"), result.optBoolean("reachable", true))

/** Reabre o rascunho original persistido em metadata.grid_editor, sem reconstruir geometria por aproximação. */
fun parsePhaseDraft(result: JSONObject): com.neurallinkgame.app.editor.EditorDraft {
    val document = JSONObject(result.getString("document"))
    val payload = document.getJSONObject("payload")
    val metadata = payload.optJSONObject("metadata")
        ?: throw IllegalArgumentException("Esta fase não possui dados de edição da grade.")
    val editor = metadata.optJSONObject("grid_editor")
        ?: throw IllegalArgumentException("Esta fase foi criada fora do editor de grade e não pode ser reaberta por ele.")
    return com.neurallinkgame.app.editor.EditorDraft.fromParams(editor).copy(
        phaseId = payload.getString("phase_id"),
        overwriteExisting = true,
    )
}

fun parsePhaseIssues(result: JSONObject): List<PhaseIssue> {
    val issues = result.optJSONArray("issues") ?: return emptyList()
    return List(issues.length()) {
        val item = issues.getJSONObject(it)
        PhaseIssue(item.optString("severity", "error"), item.optString("message"))
    }
}

fun parseExperimentList(result: JSONObject): List<ExperimentSummary> {
    val items = result.getJSONArray("experiments")
    return List(items.length()) {
        val item = items.getJSONObject(it)
        ExperimentSummary(
            item.getString("experiment_id"), item.optString("name", item.getString("experiment_id")),
            item.optString("status", "unknown"), item.optInt("latest_generation"),
        )
    }
}

fun parseCycle(item: JSONObject): CycleSummary = CycleSummary(
    generation = item.getInt("generation"),
    bestScore = item.optDouble("best_score"), meanScore = item.optDouble("mean_score"),
    worstScore = item.optDouble("worst_score"),
    completionRate = item.optDouble("completion_rate"), survivalRate = item.optDouble("survival_rate"),
    eliminated = item.optInt("eliminated_count"), diversity = item.optDouble("diversity_mean_distance"),
    stagnant = item.optBoolean("stagnant"), stopReason = item.optStringOrNull("stop_reason"),
    budgetExceeded = item.optBoolean("budget_exceeded"),
)

fun parseExperimentState(result: JSONObject): ExperimentState {
    val population = result.optJSONObject("population")?.let {
        PopulationInfo(
            it.optInt("size"), it.optInt("active"), it.optInt("completed"), it.optInt("failed"),
            it.optInt("eliminated"), it.optInt("timeout"), it.optInt("dead"),
        )
    }
    val active = result.optBoolean("active", false)
    val cycle = (result.optJSONObject("cycle") ?: result.optJSONObject("last_cycle"))?.let(::parseCycle)
    return ExperimentState(
        id = result.getString("experiment_id"),
        phaseId = result.optStringOrNull("phase_id"),
        active = active,
        generation = if (active) result.optInt("generation") else result.optInt("latest_generation"),
        generationsRun = result.optInt("generations_run"),
        population = population,
        lastCycle = cycle,
        status = result.optStringOrNull("status"),
        live = result.optBoolean("live", false),
        chatDecision = result.optBoolean("chat_decision", false),
        lifePolicy = result.optJSONObject("life_policy")?.let {
            LifePolicyInfo(it.optInt("max_steps"), it.optInt("minimum_score"))
        },
        duration = result.optJSONObject("duration")?.let {
            ExperimentDurationInfo(
                it.optString("mode", "global_steps"),
                if (it.has("limit") && !it.isNull("limit")) it.optInt("limit") else null,
                if (it.has("completion_target") && !it.isNull("completion_target")) it.optInt("completion_target") else null,
            )
        },
    )
}

fun parseHistory(result: JSONObject): History = History(
    generations = result.optJSONArray("generations").ints(),
    bestScore = result.optJSONArray("best_score").floats(),
    meanScore = result.optJSONArray("mean_score").floats(),
    completionRate = result.optJSONArray("completion_rate").floats(),
    survivalRate = result.optJSONArray("survival_rate").floats(),
    diversity = result.optJSONArray("diversity").floats(),
    newDiscoveries = result.optJSONArray("new_discoveries").floats(),
    knownDiscoveries = result.optJSONArray("known_discoveries").floats(),
)

// ---------------------------------------------------------------------------------------------
// Indicadores de aprendizado (`experiments.learning`, somente leitura)
// ---------------------------------------------------------------------------------------------

/** Agregado de uma geração; `null` quando o núcleo não tem o dado (ex.: fase sem alvo). */
data class LearningGeneration(
    val generation: Int, val populationSize: Int,
    val meanScore: Double?, val meanProgress: Double?, val bestProgress: Double?,
    val meanDistinctCells: Double?, val meanExplorationEfficiency: Double?, val meanRepeatRate: Double?,
    val successRate: Double, val floorRate: Double, val stepLimitRate: Double,
)

/** Primeiro terço contra último terço da série de uma métrica; `direction`: improved, worsened ou unchanged. */
data class TrendMetric(
    val key: String, val early: Double, val late: Double, val delta: Double, val relative: Double,
    val direction: String,
)

/** `verdict`: improving, worsening, inconclusive ou insufficient_data. */
data class LearningTrend(
    val verdict: String, val generationsAnalyzed: Int, val minimumGenerations: Int,
    val improvedMetrics: Int, val worsenedMetrics: Int, val metrics: List<TrendMetric>, val caveat: String,
)

data class KnowledgeChannels(
    val inheritedCells: Int, val chatCells: Int, val messagesReceived: Int, val actionsReused: Int,
    val active: Boolean,
)

/** Filhos de uma geração contra a média dos pais da anterior. */
data class OffspringComparison(
    val generation: Int, val childrenCompared: Int, val meanScoreDelta: Double,
    val meanDistinctCellsDelta: Double, val meanProgressDelta: Double?, val shareAboveParents: Double,
)

data class LearningReport(
    val experimentId: String, val goalKnown: Boolean, val generations: List<LearningGeneration>,
    val offspring: List<OffspringComparison>, val channels: KnowledgeChannels, val trend: LearningTrend,
)

private fun JSONObject.optDoubleOrNull(key: String): Double? =
    if (!has(key) || isNull(key)) null else getDouble(key)

fun parseLearning(result: JSONObject): LearningReport {
    val generationsJson = result.optJSONArray("generations") ?: JSONArray()
    val generations = List(generationsJson.length()) {
        val item = generationsJson.getJSONObject(it)
        LearningGeneration(
            generation = item.getInt("generation"), populationSize = item.optInt("population_size"),
            meanScore = item.optDoubleOrNull("mean_score"),
            meanProgress = item.optDoubleOrNull("mean_progress"), bestProgress = item.optDoubleOrNull("best_progress"),
            meanDistinctCells = item.optDoubleOrNull("mean_distinct_cells"),
            meanExplorationEfficiency = item.optDoubleOrNull("mean_exploration_efficiency"),
            meanRepeatRate = item.optDoubleOrNull("mean_repeat_rate"),
            successRate = item.optDouble("success_rate", 0.0), floorRate = item.optDouble("floor_rate", 0.0),
            stepLimitRate = item.optDouble("step_limit_rate", 0.0),
        )
    }
    val offspringJson = result.optJSONArray("offspring_vs_parents") ?: JSONArray()
    val offspring = List(offspringJson.length()) {
        val item = offspringJson.getJSONObject(it)
        OffspringComparison(
            generation = item.getInt("generation"), childrenCompared = item.optInt("children_compared"),
            meanScoreDelta = item.optDouble("mean_score_delta"),
            meanDistinctCellsDelta = item.optDouble("mean_distinct_cells_delta"),
            meanProgressDelta = item.optDoubleOrNull("mean_progress_delta"),
            shareAboveParents = item.optDouble("share_scoring_above_parents"),
        )
    }
    val channelsJson = result.optJSONObject("knowledge_channels")
    val channels = KnowledgeChannels(
        inheritedCells = channelsJson?.optInt("inherited_cells") ?: 0, chatCells = channelsJson?.optInt("chat_cells") ?: 0,
        messagesReceived = channelsJson?.optInt("messages_received") ?: 0,
        actionsReused = channelsJson?.optInt("actions_reused") ?: 0, active = channelsJson?.optBoolean("active") ?: false,
    )
    val trendJson = result.getJSONObject("trend")
    val metricsJson = trendJson.optJSONObject("metrics")
    val metrics = if (metricsJson == null) emptyList() else metricsJson.keys().asSequence().map { key ->
        val item = metricsJson.getJSONObject(key)
        TrendMetric(
            key, item.optDouble("early"), item.optDouble("late"), item.optDouble("delta"),
            item.optDouble("relative"), item.optString("direction", "unchanged"),
        )
    }.toList()
    return LearningReport(
        experimentId = result.getString("experiment_id"), goalKnown = result.optBoolean("goal_known", false),
        generations = generations, offspring = offspring, channels = channels,
        trend = LearningTrend(
            verdict = trendJson.optString("verdict", "insufficient_data"),
            generationsAnalyzed = trendJson.optInt("generations_analyzed"),
            minimumGenerations = trendJson.optInt("minimum_generations", 3),
            improvedMetrics = trendJson.optInt("improved_metrics"), worsenedMetrics = trendJson.optInt("worsened_metrics"),
            metrics = metrics, caveat = trendJson.optString("caveat"),
        ),
    )
}

// ---------------------------------------------------------------------------------------------
// Geração ao vivo (`experiments.live_step` / `experiments.live_frame`)
// ---------------------------------------------------------------------------------------------

/** Ponto no mundo da fase (X para a direita, Y para cima). */
data class Pt(val x: Float, val y: Float)

data class LiveMember(
    val id: String, val label: String, val x: Float, val y: Float,
    val status: String, val score: Int, val knownCells: Int, val steps: Int,
)

/** Linha do chat dos agentes; `kind`: sistema, descoberta, alerta, chegada, fim ou morte. */
data class ChatLine(val seq: Int, val tick: Int, val who: String, val memberId: String?, val kind: String, val text: String)

data class LiveTotals(val newCells: Int, val interactions: Int, val active: Int)

data class LiveFrame(
    /** Falso quando não há geração em andamento (resposta de `live_frame`). */
    val live: Boolean,
    val generation: Int, val tick: Int, val advanced: Int,
    /** Verdadeiro quando as trilhas são completas (retomada), falso quando são só o trecho novo. */
    val full: Boolean,
    val started: Boolean, val finished: Boolean,
    val members: List<LiveMember>, val trails: Map<String, List<Pt>>, val chat: List<ChatLine>,
    val totals: LiveTotals, val cycle: CycleSummary?, val status: ExperimentState?,
)

fun parseLiveFrame(result: JSONObject): LiveFrame {
    val live = result.optBoolean("live", true)
    val status = result.optJSONObject("status")?.let(::parseExperimentState)
    if (!live) {
        return LiveFrame(
            false, status?.generation ?: 0, 0, 0, true, false, false, emptyList(), emptyMap(), emptyList(),
            LiveTotals(0, 0, 0), null, status,
        )
    }
    val membersJson = result.getJSONArray("members")
    val members = List(membersJson.length()) {
        val item = membersJson.getJSONObject(it)
        LiveMember(
            item.getString("id"), item.optString("label", "#${it + 1}"),
            item.optDouble("x").toFloat(), item.optDouble("y").toFloat(),
            item.optString("status", "running"), item.optInt("score"),
            item.optInt("known_cells"), item.optInt("steps"),
        )
    }
    val trailsJson = result.optJSONObject("trails")
    val trails = HashMap<String, List<Pt>>()
    trailsJson?.keys()?.forEach { key ->
        val array = trailsJson.getJSONArray(key)
        trails[key] = List(array.length()) {
            val point = array.getJSONArray(it)
            Pt(point.getDouble(0).toFloat(), point.getDouble(1).toFloat())
        }
    }
    val chatJson = result.optJSONArray("chat") ?: JSONArray()
    val chat = List(chatJson.length()) {
        val item = chatJson.getJSONObject(it)
        ChatLine(
            item.getInt("seq"), item.optInt("tick"), item.optString("who", "sistema"),
            item.optStringOrNull("member_id"), item.optString("kind", "sistema"), item.optString("text"),
        )
    }
    val totals = result.optJSONObject("totals")?.let {
        LiveTotals(it.optInt("new_cells"), it.optInt("interactions"), it.optInt("active"))
    } ?: LiveTotals(0, 0, 0)
    return LiveFrame(
        live = true,
        generation = result.optInt("generation"), tick = result.optInt("tick"), advanced = result.optInt("advanced"),
        full = result.optBoolean("full"), started = result.optBoolean("started"),
        finished = result.optBoolean("generation_finished"),
        members = members, trails = trails, chat = chat, totals = totals,
        cycle = result.optJSONObject("cycle")?.let(::parseCycle), status = status,
    )
}

// ---------------------------------------------------------------------------------------------
// Observabilidade do laboratório (F19-A/F19-B, somente leitura; sem tela ainda)
// ---------------------------------------------------------------------------------------------

data class LayerActivitySummary(
    val layer: Int, val samples: Int, val meanAbsoluteActivation: Double, val maximumAbsoluteActivation: Double,
)

/** Um tick gravado: entradas, saídas e, por camada, pré-ativações e ativações. */
data class NeuralTick(
    val tick: Int, val inputs: List<Float>, val outputs: List<Float>,
    val preActivations: List<List<Float>>, val activations: List<List<Float>>,
)

data class NeuralActivity(
    val memberId: String, val generation: Int, val totalInWindow: Int, val returned: Int,
    val truncated: Boolean, val layerSummary: List<LayerActivitySummary>, val ticks: List<NeuralTick>,
)

data class ObservationTick(val tick: Int, val values: List<Float>)

data class EpisodeObservations(
    val memberId: String, val generation: Int, val observationSize: Int, val totalInWindow: Int,
    val returned: Int, val truncated: Boolean, val observations: List<ObservationTick>,
    /** Blocos nomeados da observação; `null` em registros sem layout gravado (anteriores ao F19-I). */
    val sensorLayout: List<SensorBlock>? = null,
)

data class SensorBlock(val name: String, val start: Int, val outputSize: Int)

/** Divide o vetor de um tick nos blocos do layout; `null` se não houver layout ou ele não couber no vetor. */
fun labelledObservation(layout: List<SensorBlock>?, values: List<Float>): List<Pair<String, List<Float>>>? {
    if (layout.isNullOrEmpty()) return null
    if (layout.any { it.start < 0 || it.outputSize < 0 || it.start + it.outputSize > values.size }) return null
    return layout.map { it.name to values.subList(it.start, it.start + it.outputSize) }
}

data class WeightChangeRow(
    val generation: Int, val offspringPairs: Int, val meanChangedParameters: Double,
    val meanAbsoluteDelta: Double, val maximumAbsoluteDelta: Double,
)

data class ProvenanceGeneration(
    val generation: Int, val codeVersion: String?, val knowledgeVersions: List<String>, val seed: Int?,
)

data class ExperimentProvenance(
    val experimentId: String, val name: String?, val status: String?, val codeVersion: String?,
    val knowledgeVersion: String?, val generations: List<ProvenanceGeneration>,
)

data class ReplaySpec(
    val episodeId: String?, val seed: Int?, val phaseId: String?, val phaseRevision: String?,
    val phaseSha256: String?, val actionCount: Int, val replayable: Boolean, val reasons: List<String>,
)

/** `trajectoryMatches` é `null` quando o registro não trazia trajetória para comparar. */
data class ReplayOutcome(
    val spec: ReplaySpec, val status: String, val score: Double, val finalTick: Int,
    val trajectoryMatches: Boolean?,
)

private fun JSONArray?.strings(): List<String> =
    if (this == null) emptyList() else List(length()) { getString(it) }

private fun JSONArray?.floatMatrix(): List<List<Float>> =
    if (this == null) emptyList() else List(length()) { getJSONArray(it).floats() }

fun parseNeuralActivity(result: JSONObject): NeuralActivity {
    val summaryJson = result.optJSONArray("layer_summary") ?: JSONArray()
    val tracesJson = result.optJSONArray("traces") ?: JSONArray()
    return NeuralActivity(
        memberId = result.getString("member_id"), generation = result.getInt("generation"),
        totalInWindow = result.optInt("total_in_window"), returned = result.optInt("returned"),
        truncated = result.optBoolean("truncated", false),
        layerSummary = List(summaryJson.length()) {
            val item = summaryJson.getJSONObject(it)
            LayerActivitySummary(
                item.getInt("layer"), item.optInt("samples"),
                item.optDouble("mean_absolute_activation"), item.optDouble("maximum_absolute_activation"),
            )
        },
        ticks = List(tracesJson.length()) {
            val item = tracesJson.getJSONObject(it)
            NeuralTick(
                tick = item.getInt("tick"), inputs = item.optJSONArray("inputs").floats(),
                outputs = item.optJSONArray("outputs").floats(),
                preActivations = item.optJSONArray("pre_activations").floatMatrix(),
                activations = item.optJSONArray("activations").floatMatrix(),
            )
        },
    )
}

fun parseEpisodeObservations(result: JSONObject): EpisodeObservations {
    val itemsJson = result.optJSONArray("observations") ?: JSONArray()
    return EpisodeObservations(
        memberId = result.getString("member_id"), generation = result.getInt("generation"),
        observationSize = result.optInt("observation_size"), totalInWindow = result.optInt("total_in_window"),
        returned = result.optInt("returned"), truncated = result.optBoolean("truncated", false),
        observations = List(itemsJson.length()) {
            val item = itemsJson.getJSONObject(it)
            ObservationTick(item.getInt("tick"), item.optJSONArray("values").floats())
        },
        sensorLayout = result.optJSONArray("sensor_layout")?.let { blocks ->
            List(blocks.length()) {
                val block = blocks.getJSONObject(it)
                SensorBlock(block.getString("name"), block.getInt("start"), block.getInt("output_size"))
            }
        },
    )
}

fun parseWeightChanges(result: JSONObject): List<WeightChangeRow> {
    val rows = result.optJSONArray("generations") ?: JSONArray()
    return List(rows.length()) {
        val item = rows.getJSONObject(it)
        WeightChangeRow(
            generation = item.getInt("generation"), offspringPairs = item.optInt("offspring_pairs"),
            meanChangedParameters = item.optDouble("mean_changed_parameters"),
            meanAbsoluteDelta = item.optDouble("mean_absolute_delta"),
            maximumAbsoluteDelta = item.optDouble("maximum_absolute_delta"),
        )
    }
}

fun parseProvenance(result: JSONObject): ExperimentProvenance {
    val rows = result.optJSONArray("generations") ?: JSONArray()
    return ExperimentProvenance(
        experimentId = result.getString("experiment_id"), name = result.optStringOrNull("name"),
        status = result.optStringOrNull("status"), codeVersion = result.optStringOrNull("code_version"),
        knowledgeVersion = result.optStringOrNull("knowledge_version"),
        generations = List(rows.length()) {
            val item = rows.getJSONObject(it)
            ProvenanceGeneration(
                generation = item.getInt("generation"), codeVersion = item.optStringOrNull("code_version"),
                knowledgeVersions = item.optJSONArray("knowledge_versions").strings(),
                seed = if (item.has("seed") && !item.isNull("seed")) item.getInt("seed") else null,
            )
        },
    )
}

fun parseReplaySpec(result: JSONObject) = ReplaySpec(
    episodeId = result.optStringOrNull("episode_id"),
    seed = if (result.has("seed") && !result.isNull("seed")) result.getInt("seed") else null,
    phaseId = result.optStringOrNull("phase_id"), phaseRevision = result.optStringOrNull("phase_revision"),
    phaseSha256 = result.optStringOrNull("phase_sha256"), actionCount = result.optInt("action_count"),
    replayable = result.optBoolean("replayable", false), reasons = result.optJSONArray("reasons").strings(),
)

fun parseReplayOutcome(result: JSONObject): ReplayOutcome {
    val replay = result.getJSONObject("replay")
    return ReplayOutcome(
        spec = parseReplaySpec(result.getJSONObject("spec")), status = replay.getString("replay_status"),
        score = replay.optDouble("replay_score"), finalTick = replay.optInt("replay_final_tick"),
        trajectoryMatches = if (replay.has("trajectory_matches") && !replay.isNull("trajectory_matches"))
            replay.getBoolean("trajectory_matches") else null,
    )
}

/** Indivíduo de uma geração gravada; `score` é `null` quando o registro não o trazia. */
data class MemberSummary(
    val memberId: String, val status: String?, val score: Double?, val actions: Int,
    val observations: Int, val networkTraceCount: Int,
)

data class GenerationMembers(val generation: Int?, val members: List<MemberSummary>)

fun parseGenerationMembers(result: JSONObject): GenerationMembers {
    val rows = result.optJSONArray("members") ?: JSONArray()
    return GenerationMembers(
        generation = if (result.has("generation") && !result.isNull("generation")) result.getInt("generation") else null,
        members = List(rows.length()) {
            val item = rows.getJSONObject(it)
            MemberSummary(
                memberId = item.getString("member_id"), status = item.optStringOrNull("status"),
                score = item.optDoubleOrNull("score"), actions = item.optInt("actions"),
                observations = item.optInt("observations"), networkTraceCount = item.optInt("network_trace_count"),
            )
        },
    )
}

/** Estado da inspeção de um indivíduo gravado (somente leitura); `replay` só existe após o pedido explícito. */
data class MemberInspection(
    val generation: Int, val memberId: String, val loading: Boolean = false,
    val activity: NeuralActivity? = null, val observations: EpisodeObservations? = null,
    val spec: ReplaySpec? = null, val error: String? = null,
    val replay: ReplayOutcome? = null, val replayError: String? = null,
    val trajectory: Trajectory? = null,
)

// ---------------------------------------------------------------------------------------------
// Comparação de experimentos (`experiments.compare`, somente leitura; F19-G)
// ---------------------------------------------------------------------------------------------

/** Um experimento da comparação: último resultado, série histórica e configuração achatada (`caminho.chave` → texto). */
data class ComparedExperiment(
    val experimentId: String, val name: String, val latestGeneration: Int?,
    val bestScore: Double?, val completionRate: Double?, val history: History,
    val settings: Map<String, String>,
)

data class ExperimentComparison(val experiments: List<ComparedExperiment>)

/** Configuração que difere entre os experimentos; `values` segue a ordem de [ExperimentComparison.experiments]. */
data class SettingDifference(val key: String, val values: List<String?>)

/** Identificação, não configuração: nunca entra na lista de diferenças. */
private val NON_CONFIGURATION_SETTINGS = setOf("name", "notes", "population.population_id", "population.generation")

/** Achata objetos aninhados em chaves com ponto; listas e valores simples viram texto. Ordem de chaves estável. */
fun flattenSettings(json: JSONObject, prefix: String = ""): Map<String, String> {
    val flat = linkedMapOf<String, String>()
    for (key in json.keys().asSequence().sorted()) {
        val path = if (prefix.isEmpty()) key else "$prefix.$key"
        val value = json.get(key)
        if (value is JSONObject) flat.putAll(flattenSettings(value, path)) else flat[path] = value.toString()
    }
    return flat
}

fun parseExperimentComparison(result: JSONObject): ExperimentComparison {
    val items = result.optJSONArray("experiments") ?: JSONArray()
    return ExperimentComparison(List(items.length()) {
        val item = items.getJSONObject(it)
        ComparedExperiment(
            experimentId = item.getString("experiment_id"),
            name = item.optString("name", item.getString("experiment_id")),
            latestGeneration = if (item.has("latest_generation") && !item.isNull("latest_generation")) item.getInt("latest_generation") else null,
            bestScore = item.optDoubleOrNull("best_score"),
            completionRate = item.optDoubleOrNull("completion_rate"),
            history = parseHistory(item.getJSONObject("history")),
            settings = flattenSettings(item.optJSONObject("metadata") ?: JSONObject()),
        )
    })
}

/** Configurações presentes em algum experimento cujo valor não é igual em todos (ausente conta como diferente). */
fun settingDifferences(comparison: ExperimentComparison): List<SettingDifference> {
    val keys = comparison.experiments.flatMap { it.settings.keys }.toSortedSet() - NON_CONFIGURATION_SETTINGS
    return keys.map { key -> SettingDifference(key, comparison.experiments.map { it.settings[key] }) }
        .filter { difference -> difference.values.distinct().size > 1 }
}

// ---------------------------------------------------------------------------------------------
// Trajetória gravada de um indivíduo (`experiments.trajectory`, somente leitura; F19-K)
// ---------------------------------------------------------------------------------------------

data class TrajectoryPoint(val tick: Int, val x: Double, val y: Double)

data class TrajectoryBounds(val minX: Double, val maxX: Double, val minY: Double, val maxY: Double)

data class Trajectory(
    val memberId: String, val generation: Int, val totalInWindow: Int, val returned: Int,
    val truncated: Boolean, val bounds: TrajectoryBounds?, val outcome: String?, val points: List<TrajectoryPoint>,
)

fun parseTrajectory(result: JSONObject): Trajectory {
    val rows = result.optJSONArray("points") ?: JSONArray()
    val box = result.optJSONObject("bounds")
    return Trajectory(
        memberId = result.getString("member_id"), generation = result.getInt("generation"),
        totalInWindow = result.optInt("total_in_window"), returned = result.optInt("returned"),
        truncated = result.optBoolean("truncated", false),
        bounds = box?.let { TrajectoryBounds(it.getDouble("min_x"), it.getDouble("max_x"), it.getDouble("min_y"), it.getDouble("max_y")) },
        outcome = result.optStringOrNull("outcome"),
        points = List(rows.length()) {
            val item = rows.getJSONObject(it)
            TrajectoryPoint(item.getInt("tick"), item.getDouble("x"), item.getDouble("y"))
        },
    )
}

/**
 * Projeta o caminho em um quadro `width` × `height` (mesma escala nos dois eixos, centrado, com margem
 * de [margin]). O eixo y segue o do mundo (para baixo na tela). Devolve lista vazia sem pontos ou limites.
 */
fun projectTrajectory(
    points: List<TrajectoryPoint>, bounds: TrajectoryBounds?, width: Float, height: Float, margin: Float = 8f,
): List<Pair<Float, Float>> {
    if (points.isEmpty() || bounds == null || width <= 2 * margin || height <= 2 * margin) return emptyList()
    val spanX = (bounds.maxX - bounds.minX).coerceAtLeast(1e-9)
    val spanY = (bounds.maxY - bounds.minY).coerceAtLeast(1e-9)
    val scale = minOf((width - 2 * margin) / spanX, (height - 2 * margin) / spanY).toFloat()
    val offsetX = (width - spanX.toFloat() * scale) / 2f
    val offsetY = (height - spanY.toFloat() * scale) / 2f
    return points.map { point ->
        (offsetX + (point.x - bounds.minX).toFloat() * scale) to (offsetY + (point.y - bounds.minY).toFloat() * scale)
    }
}

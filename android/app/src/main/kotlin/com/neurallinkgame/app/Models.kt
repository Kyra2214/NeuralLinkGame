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

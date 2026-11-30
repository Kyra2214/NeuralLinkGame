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
)

data class GridSaveResult(val phaseId: String, val reachable: Boolean)

data class PhaseIssue(val severity: String, val message: String)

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

data class ExperimentState(
    val id: String, val phaseId: String?, val active: Boolean, val generation: Int,
    val generationsRun: Int, val population: PopulationInfo?, val lastCycle: CycleSummary?,
    val status: String?,
    /** Há uma geração ao vivo em andamento no núcleo (pode ser retomada na tela ao vivo). */
    val live: Boolean = false,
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
    )
}

fun parseGridSave(result: JSONObject): GridSaveResult =
    GridSaveResult(result.getString("phase_id"), result.optBoolean("reachable", true))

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

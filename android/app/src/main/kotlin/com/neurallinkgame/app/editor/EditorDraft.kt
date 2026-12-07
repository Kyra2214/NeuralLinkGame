package com.neurallinkgame.app.editor

import org.json.JSONArray
import org.json.JSONObject
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.ceil
import kotlin.math.floor
import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt

/** Quadrado da grade: `col` cresce para a direita e `row` para baixo (linha 0 = topo). */
data class Cell(val col: Int, val row: Int)

/** Itens que o usuário pode colocar na grade. O `wire` é o tipo aceito pelo núcleo (`grid_phase.py`). */
enum class BlockType(
    val wire: String, val label: String, val blocksPath: Boolean, val circular: Boolean = false,
) {
    Floor("floor", "Piso", false),
    Path("path", "Caminho", false),
    Wall("wall", "Parede", true),
    Obstacle("obstacle", "Obstáculo", true),
    Platform("platform", "Plataforma", true),
    Trap("trap", "Armadilha", false, true),
    Hazard("damage_zone", "Perigo", false, true),
    SafeZone("safe_zone", "Zona segura", false, true),
    Key("key", "Chave", false, true),
    Door("door", "Porta", true),
    Teleporter("teleporter", "Teletransporte", false, true),
    Crate("crate", "Caixa", true),
    MovingObstacle("moving_obstacle", "Obstáculo móvel", true),
    Enemy("enemy", "Inimigo", false, true),
}

data class EditorRuleCondition(
    val type: String,
    val targetEntityId: String? = null,
    val radius: Double? = null,
    val itemId: String? = null,
    val eventName: String? = null,
    val sourceEntityId: String? = null,
)

data class EditorRuleAction(
    val type: String,
    val state: String? = null,
    val eventName: String? = null,
    val targetEntityId: String? = null,
    val isOpen: Boolean? = null,
    val enabled: Boolean? = null,
    val impulse: Double? = null,
    val payloadJson: String? = null,
)

data class EditorScenarioRule(
    val condition: EditorRuleCondition,
    val actions: List<EditorRuleAction>,
    val once: Boolean = true,
)

private fun EditorScenarioRule.toJson(): JSONObject {
    val conditionJson = JSONObject().put("type", condition.type)
    condition.targetEntityId?.let { conditionJson.put("target_entity_id", it) }
    condition.radius?.let { conditionJson.put("radius", it) }
    condition.itemId?.let { conditionJson.put("item_id", it) }
    condition.eventName?.let { conditionJson.put("event_name", it) }
    condition.sourceEntityId?.let { conditionJson.put("source_entity_id", it) }
    val actionsJson = JSONArray()
    actions.forEach { action ->
        val item = JSONObject().put("type", action.type)
        action.state?.let { item.put("state", it) }
        action.eventName?.let { item.put("event_name", it) }
        action.targetEntityId?.let {
            if (action.type == "open_door") item.put("door_entity_id", it)
            else item.put("target_entity_id", it)
        }
        action.isOpen?.let { item.put("is_open", it) }
        action.enabled?.let { item.put("enabled", it) }
        action.impulse?.let { item.put("impulse", it) }
        action.payloadJson?.let { payload ->
            item.put("payload", JSONObject(payload))
        }
        actionsJson.put(item)
    }
    return JSONObject().put("condition", conditionJson).put("actions", actionsJson).put("once", once)
}

private fun parseEditorRules(array: JSONArray?): List<EditorScenarioRule> {
    if (array == null) return emptyList()
    return List(array.length()) { index ->
        val rule = array.getJSONObject(index)
        val rawCondition = rule.getJSONObject("condition")
        val condition = EditorRuleCondition(
            type = rawCondition.getString("type"),
            targetEntityId = rawCondition.optString("target_entity_id").takeIf { it.isNotBlank() },
            radius = if (rawCondition.has("radius")) rawCondition.optDouble("radius") else null,
            itemId = rawCondition.optString("item_id").takeIf { it.isNotBlank() },
            eventName = rawCondition.optString("event_name").takeIf { it.isNotBlank() },
            sourceEntityId = rawCondition.optString("source_entity_id").takeIf { it.isNotBlank() },
        )
        val rawActions = rule.optJSONArray("actions") ?: JSONArray()
        val actions = List(rawActions.length()) { actionIndex ->
            val item = rawActions.getJSONObject(actionIndex)
            EditorRuleAction(
                type = item.getString("type"),
                state = item.optString("state").takeIf { it.isNotBlank() },
                eventName = item.optString("event_name").takeIf { it.isNotBlank() },
                targetEntityId = (item.optString("target_entity_id")
                    .ifBlank { item.optString("door_entity_id") }).takeIf { it.isNotBlank() },
                isOpen = if (item.has("is_open")) item.optBoolean("is_open") else null,
                enabled = if (item.has("enabled")) item.optBoolean("enabled") else null,
                impulse = if (item.has("impulse")) item.optDouble("impulse") else null,
                payloadJson = item.optJSONObject("payload")?.toString(),
            )
        }
        EditorScenarioRule(condition, actions, rule.optBoolean("once", true))
    }
}

/** Motivo pelo qual a fase ainda não pode ser salva ou testada. */
data class ReadinessIssue(val blockIndex: Int?, val message: String, val needsRoute: Boolean = false)

/** Retângulo de quadrados: [w] × [h] a partir de ([col], [row]). */
data class GridBlock(
    val type: BlockType, val col: Int, val row: Int, val w: Int, val h: Int,
    val rotationDegrees: Double = 0.0,
    val layerId: String = "default",
    /** Deslocamento contínuo do centro, em unidades de célula, sem alterar a âncora inteira. */
    val offsetX: Double = 0.0,
    val offsetY: Double = 0.0,
    val keyId: String = if (type == BlockType.Key) "main-key" else "",
    val doorOpen: Boolean = false,
    val dangerous: Boolean = false,
    val cooldownSteps: Int = 1,
    val autoPickup: Boolean = false,
    val maximumImpulse: Double = 5.0,
    val teleporterPairId: String = "",
    val route: List<Cell> = emptyList(),
    val speed: Double = 1.0,
    val loop: Boolean = false,
    val radiusOverride: Double? = null,
    val damage: Double = 1.0,
    val triggerMode: String = "contact",
    val triggerRange: Double = 1.0,
    val delaySeconds: Double = 1.0,
    val behavior: String = "patrol",
    val targetEntityId: String = "",
    val guardTargetId: String = "",
    val detectionRange: Double = 5.0,
    val fovDegrees: Double = 360.0,
    val guardRadius: Double = 2.0,
    val objective: String = "protect",
    val thickness: Double = 0.25,
    val colorOverride: String? = null,
    /** Identidade persistente do grupo visual ao qual este bloco pertence. */
    val groupId: String? = null,
    /** Regras visuais de condição → ações anexadas à entidade. */
    val rules: List<EditorScenarioRule> = emptyList(),
) {
    init {
        require(rotationDegrees.isFinite() && rotationDegrees >= 0.0 && rotationDegrees < 360.0)
        require(offsetX.isFinite() && offsetX >= -0.5 && offsetX < 0.5)
        require(offsetY.isFinite() && offsetY >= -0.5 && offsetY < 0.5)
        require(cooldownSteps >= 0)
        require(maximumImpulse.isFinite() && maximumImpulse >= 0.0)
        require(speed.isFinite() && speed >= 0.0)
        require(radiusOverride == null || (radiusOverride.isFinite() && radiusOverride > 0.0))
        require(damage.isFinite() && damage >= 0.0)
        require(triggerMode in setOf("contact", "proximity", "timed"))
        require(triggerRange.isFinite() && triggerRange >= 0.0)
        require(delaySeconds.isFinite() && delaySeconds >= 0.0)
        require(behavior in setOf("patrol", "pursue", "guard"))
        require(detectionRange.isFinite() && detectionRange >= 0.0)
        require(fovDegrees.isFinite() && fovDegrees in 0.0..360.0)
        require(guardRadius.isFinite() && guardRadius >= 0.0)
        require(objective.isNotBlank())
        require(thickness.isFinite() && thickness > 0.0)
        require(colorOverride == null || Regex("^#[0-9A-Fa-f]{6}$").matches(colorOverride))
        require(groupId == null || (groupId.isNotBlank() && groupId.length <= 64))
        require(rules.all { it.actions.isNotEmpty() })
        if (type == BlockType.Key) require(keyId.isNotBlank())
    }

    // col/row representam o canto superior esquerdo da caixa delimitadora da forma rotacionada.
    private val radians: Double get() = Math.toRadians(rotationDegrees)
    val physicalWidth: Double get() = if (type == BlockType.Path) {
        if (w >= h) maxOf(w, h).toDouble() else thickness
    } else w.toDouble()
    val physicalHeight: Double get() = if (type == BlockType.Path) {
        if (w >= h) thickness else maxOf(w, h).toDouble()
    } else h.toDouble()
    val footprintWidth: Int get() = if (type.circular) w else
        ceil(abs(physicalWidth * cos(radians)) + abs(physicalHeight * sin(radians)) - 1e-9).toInt().coerceAtLeast(1)
    val footprintHeight: Int get() = if (type.circular) h else
        ceil(abs(physicalWidth * sin(radians)) + abs(physicalHeight * cos(radians)) - 1e-9).toInt().coerceAtLeast(1)
    val radius: Double get() = radiusOverride ?: when (type) {
        BlockType.Trap -> maxOf(0.5, minOf(w, h) / 2.0)
        BlockType.Key -> 0.2
        BlockType.Teleporter -> 0.4
        BlockType.Enemy -> 0.4
        BlockType.Hazard, BlockType.SafeZone -> maxOf(0.75, minOf(w, h) / 2.0)
        else -> 0.0
    }

    /** Interseção da forma com a célula; círculos usam distância ao quadrado mais próximo. */
    fun covers(cell: Cell): Boolean {
        val centerX = col + (if (type == BlockType.Path) w else footprintWidth) / 2.0 + offsetX
        val centerY = row + (if (type == BlockType.Path) h else footprintHeight) / 2.0 + offsetY
        if (type.circular) {
            val radius = radius
            val nearestX = centerX.coerceIn(cell.col.toDouble(), cell.col + 1.0)
            val nearestY = centerY.coerceIn(cell.row.toDouble(), cell.row + 1.0)
            val dx = centerX - nearestX
            val dy = centerY - nearestY
            return dx * dx + dy * dy < radius * radius - 1e-9
        }
        val angle = rotationDegrees % 90.0
        if (type != BlockType.Path && (angle < 1e-9 || 90.0 - angle < 1e-9) && abs(offsetX) < 1e-9 && abs(offsetY) < 1e-9) {
            return cell.col in col until col + footprintWidth &&
                cell.row in row until row + footprintHeight
        }
        val cosine = cos(radians)
        val sine = sin(radians)
        val centerWidth = if (type == BlockType.Path) w else footprintWidth
        val centerHeight = if (type == BlockType.Path) h else footprintHeight
        val dx = cell.col + 0.5 - (col + centerWidth / 2.0 + offsetX)
        val dy = cell.row + 0.5 - (row + centerHeight / 2.0 + offsetY)
        val halfW = physicalWidth / 2.0
        val halfH = physicalHeight / 2.0
        val cellHalf = 0.5
        val epsilon = 1e-9
        return abs(dx) < cellHalf + halfW * abs(cosine) + halfH * abs(sine) - epsilon &&
            abs(dy) < cellHalf + halfW * abs(sine) + halfH * abs(cosine) - epsilon &&
            abs(dx * cosine + dy * sine) < halfW + cellHalf * (abs(cosine) + abs(sine)) - epsilon &&
            abs(-dx * sine + dy * cosine) < halfH + cellHalf * (abs(sine) + abs(cosine)) - epsilon
    }
}

/** Camada visual persistida no documento de fase. */
data class EditorLayer(
    val id: String,
    val name: String,
    val order: Int = 0,
    val visible: Boolean = true,
    val locked: Boolean = false,
)

/** Resultado de uma edição: o rascunho (inalterado se houve erro) e a mensagem de recusa, se houver. */
data class EditResult(val draft: EditorDraft, val error: String? = null)

/**
 * Rascunho de fase em grade. Imutável: cada edição devolve um novo rascunho.
 * As regras definitivas são validadas de novo pelo núcleo ao salvar.
 */
data class EditorDraft(
    val name: String,
    val cols: Int,
    val rows: Int,
    val start: Cell? = null,
    val goal: Cell? = null,
    val blocks: List<GridBlock> = emptyList(),
    val layers: List<EditorLayer> = listOf(EditorLayer("default", "Principal")),
    val activeLayerId: String = "default",
    val phaseId: String? = null,
    val overwriteExisting: Boolean = false,
) {
    private fun layer(id: String): EditorLayer? = layers.firstOrNull { it.id == id }
    private fun editable(block: GridBlock): Boolean =
        layer(block.layerId)?.let { it.visible && !it.locked } == true

    /** Limites geométricos reais, incluindo rotação e deslocamento subcelular. */
    private fun insideGrid(block: GridBlock): Boolean {
        val angle = Math.toRadians(block.rotationDegrees)
        val halfX = if (block.type.circular) block.radius else
            (block.physicalWidth * abs(cos(angle)) + block.physicalHeight * abs(sin(angle))) / 2.0
        val halfY = if (block.type.circular) block.radius else
            (block.physicalWidth * abs(sin(angle)) + block.physicalHeight * abs(cos(angle))) / 2.0
        val centerX = block.col + block.footprintWidth / 2.0 + block.offsetX
        val centerY = block.row + block.footprintHeight / 2.0 + block.offsetY
        return centerX - halfX >= -1e-9 && centerY - halfY >= -1e-9 &&
            centerX + halfX <= cols + 1e-9 && centerY + halfY <= rows + 1e-9
    }

    /** Colisão por células realmente tocadas pela forma, inclusive fora do footprint inteiro. */
    private fun overlaps(first: GridBlock, second: GridBlock): Boolean {
        if ((!first.type.blocksPath && first.type != BlockType.Path) ||
            (!second.type.blocksPath && second.type != BlockType.Path)) return false
        val angle = Math.toRadians(first.rotationDegrees)
        val halfX = if (first.type.circular) first.radius else
            (first.physicalWidth * abs(cos(angle)) + first.physicalHeight * abs(sin(angle))) / 2.0
        val halfY = if (first.type.circular) first.radius else
            (first.physicalWidth * abs(sin(angle)) + first.physicalHeight * abs(cos(angle))) / 2.0
        val centerX = first.col + first.footprintWidth / 2.0 + first.offsetX
        val centerY = first.row + first.footprintHeight / 2.0 + first.offsetY
        val minCol = kotlin.math.floor(centerX - halfX - 0.5).toInt().coerceAtLeast(0)
        val maxCol = kotlin.math.ceil(centerX + halfX + 0.5).toInt().coerceAtMost(cols)
        val minRow = kotlin.math.floor(centerY - halfY - 0.5).toInt().coerceAtLeast(0)
        val maxRow = kotlin.math.ceil(centerY + halfY + 0.5).toInt().coerceAtMost(rows)
        return (minCol until maxCol).any { col ->
            (minRow until maxRow).any { row ->
                val cell = Cell(col, row)
                first.covers(cell) && second.covers(cell)
            }
        }
    }
    private fun blocksMarker(block: GridBlock): Boolean =
        block.type.blocksPath && (
            (start != null && block.covers(start)) || (goal != null && block.covers(goal))
        )

    fun isVisible(block: GridBlock): Boolean = layer(block.layerId)?.visible == true
    fun isLocked(block: GridBlock): Boolean = layer(block.layerId)?.locked != false

    fun addLayer(name: String): EditResult {
        val clean = name.trim().ifBlank { "Camada " + (layers.size + 1) }
        var suffix = layers.size + 1
        var id = "layer-" + suffix
        while (layers.any { it.id == id }) { suffix += 1; id = "layer-" + suffix }
        val next = EditorLayer(id, clean, layers.size)
        return EditResult(copy(layers = layers + next, activeLayerId = id))
    }

    fun setActiveLayer(id: String): EditResult {
        if (layer(id) == null) return EditResult(this, "Camada inexistente.")
        return EditResult(copy(activeLayerId = id))
    }

    fun updateLayer(id: String, visible: Boolean? = null, locked: Boolean? = null): EditResult {
        if (layer(id) == null) return EditResult(this, "Camada inexistente.")
        val updated = layers.map { item ->
            if (item.id == id) item.copy(
                visible = visible ?: item.visible,
                locked = locked ?: item.locked,
            ) else item
        }
        return EditResult(copy(layers = updated))
    }
    fun moveLayer(id: String, direction: Int): EditResult {
        if (id == "default") return EditResult(this, "A camada Principal permanece no topo.")
        if (direction != -1 && direction != 1) return EditResult(this, "Direção de reordenação inválida.")
        val ordered = layers.sortedBy { it.order }.toMutableList()
        val index = ordered.indexOfFirst { it.id == id }
        if (index < 0) return EditResult(this, "Camada inexistente.")
        val target = (index + direction).coerceIn(1, ordered.lastIndex)
        if (target == index) return EditResult(this, "A camada já está nessa posição.")
        val item = ordered.removeAt(index)
        ordered.add(target, item)
        return EditResult(copy(layers = ordered.mapIndexed { order, layer -> layer.copy(order = order) }))
    }

    fun deleteLayer(id: String, moveBlocksToLayerId: String = "default"): EditResult {
        if (id == "default") return EditResult(this, "A camada Principal não pode ser excluída.")
        if (id == moveBlocksToLayerId) return EditResult(this, "Escolha outra camada de destino.")
        if (layer(id) == null) return EditResult(this, "Camada inexistente.")
        if (layer(moveBlocksToLayerId) == null) return EditResult(this, "Camada de destino inexistente.")
        val updatedLayers = layers.filterNot { it.id == id }.sortedBy { it.order }
            .mapIndexed { order, item -> item.copy(order = order) }
        val updatedBlocks = blocks.map { block ->
            if (block.layerId == id) block.copy(layerId = moveBlocksToLayerId) else block
        }
        return EditResult(copy(
            layers = updatedLayers,
            blocks = updatedBlocks,
            activeLayerId = if (activeLayerId == id) moveBlocksToLayerId else activeLayerId,
        ))
    }

    fun brokenReferenceCount(blockIndex: Int): Int {
        val block = blocks.getOrNull(blockIndex) ?: return 0
        val validIds = blocks.indices.map { "block-" + (it + 1).toString().padStart(4, '0') }.toSet() +
            setOf("start", "goal", "$" + "agent")
        val references = buildList {
            add(block.targetEntityId)
            add(block.guardTargetId)
            block.rules.forEach { rule ->
                add(rule.condition.targetEntityId.orEmpty())
                add(rule.condition.sourceEntityId.orEmpty())
                rule.actions.forEach { add(it.targetEntityId.orEmpty()) }
            }
        }
        val broken = references.count { reference ->
            reference.startsWith("__missing__:") ||
                (reference.startsWith("block-") && reference !in validIds)
        }
        val pairBroken = if (block.type == BlockType.Teleporter && block.teleporterPairId.isNotBlank()) {
            blocks.count {
                it.type == BlockType.Teleporter && it.teleporterPairId == block.teleporterPairId
            } != 2
        } else false
        return broken + if (pairBroken) 1 else 0
    }

    fun contains(cell: Cell): Boolean = cell.col in 0 until cols && cell.row in 0 until rows

    fun setPoint(isStart: Boolean, cell: Cell): EditResult {
        val baseLayer = layer("default")
            ?: return EditResult(this, "A camada Principal não existe.")
        if (baseLayer.locked) return EditResult(this, "A camada Principal está bloqueada.")
        if (!baseLayer.visible) return EditResult(this, "A camada Principal está oculta.")
        if (!contains(cell)) return EditResult(this, "Fora da grade.")
        val other = if (isStart) goal else start
        if (cell == other) return EditResult(this, "A e B não podem ocupar o mesmo quadrado.")
        if (blocks.any { it.type.blocksPath && it.covers(cell) }) return EditResult(this, "Há um bloqueador neste quadrado; apague-o antes.")
        return EditResult(if (isStart) copy(start = cell) else copy(goal = cell))
    }

    /** Coloca um retângulo entre dois quadrados (qualquer ordem), cortado nos limites da grade. */
    fun addBlock(type: BlockType, a: Cell, b: Cell): EditResult {
        val c0 = minOf(a.col, b.col).coerceIn(0, cols - 1)
        val c1 = maxOf(a.col, b.col).coerceIn(0, cols - 1)
        val r0 = minOf(a.row, b.row).coerceIn(0, rows - 1)
        val r1 = maxOf(a.row, b.row).coerceIn(0, rows - 1)
        val active = layer(activeLayerId) ?: return EditResult(this, "Selecione uma camada válida.")
        if (active.locked) return EditResult(this, "A camada ativa está bloqueada.")
        if (!active.visible) return EditResult(this, "A camada ativa está oculta.")
        val block = GridBlock(type, c0, r0, c1 - c0 + 1, r1 - r0 + 1, layerId = activeLayerId)
        if (!insideGrid(block)) return EditResult(this, "O elemento ultrapassaria os limites da grade.")
        if (blocksMarker(block)) {
            return EditResult(this, "O bloco cobriria o ponto A ou B.")
        }
        if (blocks.any { overlaps(block, it) }) {
            return EditResult(this, "O bloco não pode sobrepor outro bloco.")
        }
        if (blocks.size >= MAX_BLOCKS) return EditResult(this, "Limite de $MAX_BLOCKS blocos por fase.")
        return EditResult(copy(blocks = blocks + block))
    }

    /** Bloco de tamanho fixo ancorado no canto superior esquerdo [anchor]; corta na borda da grade. */
    fun addSized(type: BlockType, anchor: Cell, w: Int, h: Int): EditResult =
        addBlock(type, anchor, Cell(anchor.col + w.coerceAtLeast(1) - 1, anchor.row + h.coerceAtLeast(1) - 1))

    /** Cria um segmento contínuo de caminho entre os centros de duas células. */
    fun addPathSegment(from: Cell, to: Cell, thickness: Double = 0.25): EditResult {
        if (!contains(from) || !contains(to)) return EditResult(this, "O caminho precisa começar e terminar dentro da grade.")
        if (!thickness.isFinite() || thickness <= 0.0) {
            return EditResult(this, "A espessura do caminho deve ser positiva e finita.")
        }
        val active = layer(activeLayerId) ?: return EditResult(this, "Selecione uma camada válida.")
        if (active.locked) return EditResult(this, "A camada ativa está bloqueada.")
        if (!active.visible) return EditResult(this, "A camada ativa está oculta.")
        val startX = from.col + 0.5
        val startY = from.row + 0.5
        val endX = to.col + 0.5
        val endY = to.row + 0.5
        val deltaX = endX - startX
        val deltaY = endY - startY
        val length = maxOf(1.0, sqrt(deltaX * deltaX + deltaY * deltaY))
        val width = ceil(length - 1e-9).toInt().coerceAtLeast(1)
        if (width > MAX_SIDE) return EditResult(this, "O caminho excede o comprimento máximo permitido.")
        val angle = (Math.toDegrees(atan2(deltaY, deltaX)) + 360.0) % 360.0
        val centerX = (startX + endX) / 2.0
        val centerY = (startY + endY) / 2.0
        val rawCol = centerX - width / 2.0
        val rawRow = centerY - 0.5
        val col = floor(rawCol + 0.5).toInt()
        val row = floor(rawRow + 0.5).toInt()
        val block = GridBlock(
            type = BlockType.Path,
            col = col,
            row = row,
            w = width,
            h = 1,
            rotationDegrees = angle,
            layerId = activeLayerId,
            offsetX = rawCol - col,
            offsetY = rawRow - row,
            thickness = thickness,
        )
        if (!insideGrid(block)) return EditResult(this, "O caminho ultrapassaria os limites da grade.")
        if (blocksMarker(block)) return EditResult(this, "O caminho não pode cobrir A ou B.")
        if (blocks.any { overlaps(block, it) }) return EditResult(this, "O caminho não pode sobrepor outro bloco.")
        if (blocks.size >= MAX_BLOCKS) return EditResult(this, "Limite de $MAX_BLOCKS blocos por fase.")
        return EditResult(copy(blocks = blocks + block))
    }

    /** Move um bloco inteiro pela diferença de células, preservando seu tamanho e tipo. */
    fun moveBlock(index: Int, deltaCol: Int, deltaRow: Int): EditResult {
        val block = blocks.getOrNull(index) ?: return EditResult(this, "Selecione um bloco válido.")
        if (!editable(block)) return EditResult(this, "O bloco pertence a uma camada bloqueada.")
        val moved = block.copy(col = block.col + deltaCol, row = block.row + deltaRow)
        if (!insideGrid(moved)) return EditResult(this, "O bloco não pode sair dos limites da grade.")
        if (blocksMarker(moved)) {
            return EditResult(this, "O bloco não pode cobrir A ou B.")
        }
        if (blocks.filterIndexed { i, _ -> i != index }.any { overlaps(moved, it) }) {
            return EditResult(this, "O bloco não pode sobrepor outro bloco.")
        }
        return EditResult(copy(blocks = blocks.mapIndexed { i, item -> if (i == index) moved else item }))
    }

    /** Duplica o bloco deslocando-o uma célula para baixo e à direita. */
    fun duplicateBlock(index: Int): EditResult {
        val block = blocks.getOrNull(index) ?: return EditResult(this, "Selecione um bloco válido.")
        if (!editable(block)) return EditResult(this, "O bloco pertence a uma camada bloqueada.")
        val duplicate = block.copy(col = block.col + 1, row = block.row + 1)
        if (!insideGrid(duplicate)) {
            return EditResult(this, "Não há espaço para duplicar o bloco nessa direção.")
        }
        if (blocksMarker(duplicate)) {
            return EditResult(this, "A cópia cobriria o ponto A ou B.")
        }
        if (blocks.any { other -> overlaps(duplicate, other) }) {
            return EditResult(this, "Não há espaço livre para a cópia do bloco.")
        }
        if (blocks.size >= MAX_BLOCKS) return EditResult(this, "Limite de $MAX_BLOCKS blocos por fase.")
        return EditResult(copy(blocks = blocks + duplicate))
    }

    /** Gira o bloco em passos de 90 graus, mantendo o canto superior esquerdo da área ocupada. */
    fun rotateBlock(index: Int): EditResult {
        val block = blocks.getOrNull(index) ?: return EditResult(this, "Selecione um bloco válido.")
        if (!editable(block)) return EditResult(this, "O bloco pertence a uma camada bloqueada.")
        if (block.type.circular) return EditResult(this, "Elementos circulares não precisam de rotação.")
        val rotated = block.copy(rotationDegrees = (block.rotationDegrees + 90.0) % 360.0)
        if (!insideGrid(rotated)) {
            return EditResult(this, "A rotação ultrapassaria os limites da grade.")
        }
        if (blocksMarker(rotated)) {
            return EditResult(this, "A rotação ocuparia o ponto A ou B.")
        }
        val others = blocks.filterIndexed { i, _ -> i != index }
        if (others.any { other -> overlaps(rotated, other) }) {
            return EditResult(this, "A rotação sobreporia outro bloco.")
        }
        return EditResult(copy(blocks = blocks.mapIndexed { i, item -> if (i == index) rotated else item }))
    }

    /** Move blocos em coordenadas contínuas de célula, normalizando offsets sem saltos. */
    fun moveBlocksByOffset(indices: Set<Int>, deltaX: Double, deltaY: Double): EditResult {
        if (indices.isEmpty() || indices.any { it !in blocks.indices }) {
            return EditResult(this, "Selecione blocos válidos.")
        }
        if (!deltaX.isFinite() || !deltaY.isFinite()) return EditResult(this, "Deslocamento inválido.")
        if (indices.any { !editable(blocks[it]) }) {
            return EditResult(this, "A seleção contém blocos de camadas bloqueadas.")
        }
        val moved = blocks.mapIndexed { index, block ->
            if (index !in indices) block else {
                val rawX = block.offsetX + deltaX
                val rawY = block.offsetY + deltaY
                val shiftX = kotlin.math.floor(rawX + 0.5).toInt()
                val shiftY = kotlin.math.floor(rawY + 0.5).toInt()
                block.copy(
                    col = block.col + shiftX,
                    row = block.row + shiftY,
                    offsetX = rawX - shiftX,
                    offsetY = rawY - shiftY,
                )
            }
        }
        val selected = moved.filterIndexed { index, _ -> index in indices }
        if (selected.any { !insideGrid(it) }) return EditResult(this, "O grupo não pode sair dos limites da grade.")
        if (selected.any { blocksMarker(it) }) return EditResult(this, "O grupo não pode cobrir A ou B.")
        val stationary = moved.filterIndexed { index, _ -> index !in indices }
        if (selected.indices.any { i ->
                (i + 1 until selected.size).any { j -> overlaps(selected[i], selected[j]) }
            } || selected.any { block -> stationary.any { overlaps(block, it) } }) {
            return EditResult(this, "O grupo não pode sobrepor outros blocos.")
        }
        return EditResult(copy(blocks = moved))
    }

    /** Move vários blocos como um grupo, mantendo suas posições relativas. */
    fun moveBlocks(indices: Set<Int>, deltaCol: Int, deltaRow: Int): EditResult {
        if (indices.isEmpty() || indices.any { it !in blocks.indices }) {
            return EditResult(this, "Selecione blocos válidos.")
        }
        if (indices.any { !editable(blocks[it]) }) return EditResult(this, "A seleção contém blocos de camadas bloqueadas.")
        val moved = blocks.mapIndexed { index, block ->
            if (index in indices) block.copy(col = block.col + deltaCol, row = block.row + deltaRow)
            else block
        }
        val selected = moved.filterIndexed { index, _ -> index in indices }
        if (selected.any { !insideGrid(it) }) {
            return EditResult(this, "O grupo não pode sair dos limites da grade.")
        }
        if (selected.any { blocksMarker(it) }) {
            return EditResult(this, "O grupo não pode cobrir A ou B.")
        }
        val stationary = moved.filterIndexed { index, _ -> index !in indices }
        if (selected.indices.any { i ->
                (i + 1 until selected.size).any { j -> overlaps(selected[i], selected[j]) }
            } || selected.any { block -> stationary.any { overlaps(block, it) } }) {
            return EditResult(this, "O grupo não pode sobrepor outros blocos.")
        }
        return EditResult(copy(blocks = moved))
    }

    private fun blockBounds(block: GridBlock): DoubleArray {
        val angle = Math.toRadians(block.rotationDegrees)
        val centerWidth = if (block.type == BlockType.Path) block.w else block.footprintWidth
        val centerHeight = if (block.type == BlockType.Path) block.h else block.footprintHeight
        val centerX = block.col + centerWidth / 2.0 + block.offsetX
        val centerY = block.row + centerHeight / 2.0 + block.offsetY
        val halfX = if (block.type.circular) block.radius else
            (block.physicalWidth * abs(cos(angle)) + block.physicalHeight * abs(sin(angle))) / 2.0
        val halfY = if (block.type.circular) block.radius else
            (block.physicalWidth * abs(sin(angle)) + block.physicalHeight * abs(cos(angle))) / 2.0
        return doubleArrayOf(
            centerX - halfX, centerY - halfY, centerX + halfX, centerY + halfY,
            centerX, centerY,
        )
    }

    private fun shiftBlock(block: GridBlock, deltaX: Double, deltaY: Double): GridBlock {
        val rawX = block.offsetX + deltaX
        val rawY = block.offsetY + deltaY
        val shiftX = floor(rawX + 0.5).toInt()
        val shiftY = floor(rawY + 0.5).toInt()
        return block.copy(
            col = block.col + shiftX,
            row = block.row + shiftY,
            offsetX = rawX - shiftX,
            offsetY = rawY - shiftY,
        )
    }

    private fun validateGroupPositions(indices: Set<Int>, moved: List<GridBlock>): EditResult {
        if (indices.isEmpty() || indices.any { it !in blocks.indices }) {
            return EditResult(this, "Selecione blocos válidos.")
        }
        if (indices.any { !editable(blocks[it]) }) {
            return EditResult(this, "A seleção contém blocos de camadas bloqueadas.")
        }
        val selected = moved.filterIndexed { index, _ -> index in indices }
        if (selected.any { !insideGrid(it) }) return EditResult(this, "O grupo não pode sair dos limites da grade.")
        if (selected.any { blocksMarker(it) }) return EditResult(this, "O grupo não pode cobrir A ou B.")
        val stationary = moved.filterIndexed { index, _ -> index !in indices }
        if (selected.indices.any { i ->
                (i + 1 until selected.size).any { j -> overlaps(selected[i], selected[j]) }
            } || selected.any { block -> stationary.any { overlaps(block, it) } }) {
            return EditResult(this, "O grupo não pode sobrepor outros blocos.")
        }
        return EditResult(copy(blocks = moved))
    }

    /** Alinha os blocos selecionados pelas bordas ou centros de suas caixas físicas. */
    fun alignBlocks(indices: Set<Int>, alignment: String): EditResult {
        if (indices.size < 2 || indices.any { it !in blocks.indices }) {
            return EditResult(this, "Selecione ao menos dois blocos válidos para alinhar.")
        }
        if (indices.any { !editable(blocks[it]) }) {
            return EditResult(this, "A seleção contém blocos de camadas bloqueadas.")
        }
        val bounds = indices.associateWith { blockBounds(blocks[it]) }
        val target = when (alignment) {
            "left" -> bounds.values.minOf { it[0] }
            "center_x" -> (bounds.values.minOf { it[0] } + bounds.values.maxOf { it[2] }) / 2.0
            "right" -> bounds.values.maxOf { it[2] }
            "top" -> bounds.values.minOf { it[1] }
            "center_y" -> (bounds.values.minOf { it[1] } + bounds.values.maxOf { it[3] }) / 2.0
            "bottom" -> bounds.values.maxOf { it[3] }
            else -> return EditResult(this, "Alinhamento desconhecido.")
        }
        val moved = blocks.mapIndexed { index, block ->
            val box = bounds[index] ?: return@mapIndexed block
            val delta = when (alignment) {
                "left" -> target + (box[2] - box[0]) / 2.0 - box[4]
                "center_x" -> target - box[4]
                "right" -> target - (box[2] - box[0]) / 2.0 - box[4]
                "top" -> target + (box[3] - box[1]) / 2.0 - box[5]
                "center_y" -> target - box[5]
                "bottom" -> target - (box[3] - box[1]) / 2.0 - box[5]
                else -> 0.0
            }
            if (alignment in setOf("left", "center_x", "right")) shiftBlock(block, delta, 0.0)
            else shiftBlock(block, 0.0, delta)
        }
        return validateGroupPositions(indices, moved)
    }

    /** Distribui uniformemente o espaço livre entre três ou mais blocos no eixo informado. */
    fun distributeBlocks(indices: Set<Int>, axis: String): EditResult {
        if (indices.size < 3 || indices.any { it !in blocks.indices }) {
            return EditResult(this, "Selecione ao menos três blocos válidos para distribuir.")
        }
        if (axis !in setOf("horizontal", "vertical")) {
            return EditResult(this, "Eixo de distribuição desconhecido.")
        }
        if (indices.any { !editable(blocks[it]) }) {
            return EditResult(this, "A seleção contém blocos de camadas bloqueadas.")
        }
        val sorted = indices.sortedWith(compareBy<Int> {
            val box = blockBounds(blocks[it])
            if (axis == "horizontal") box[4] else box[5]
        }.thenBy { it })
        val boxes = sorted.associateWith { blockBounds(blocks[it]) }
        val firstBox = boxes.getValue(sorted.first())
        val lastBox = boxes.getValue(sorted.last())
        val start = if (axis == "horizontal") firstBox[0] else firstBox[1]
        val end = if (axis == "horizontal") lastBox[2] else lastBox[3]
        val sizes = sorted.map { index ->
            val box = boxes.getValue(index)
            if (axis == "horizontal") box[2] - box[0] else box[3] - box[1]
        }
        val gap = (end - start - sizes.sum()) / (sorted.size - 1)
        var cursor = start
        val desiredCenters = mutableMapOf<Int, Double>()
        sorted.forEachIndexed { position, index ->
            val size = sizes[position]
            desiredCenters[index] = cursor + size / 2.0
            cursor += size + gap
        }
        val moved = blocks.mapIndexed { index, block ->
            val desired = desiredCenters[index] ?: return@mapIndexed block
            val box = boxes.getValue(index)
            if (axis == "horizontal") shiftBlock(block, desired - box[4], 0.0)
            else shiftBlock(block, 0.0, desired - box[5])
        }
        return validateGroupPositions(indices, moved)
    }

    /** Gira a seleção em 90 graus ao redor do centro do conjunto, preservando posições relativas. */
    fun rotateBlocks(indices: Set<Int>): EditResult {
        if (indices.size < 2 || indices.any { it !in blocks.indices }) {
            return EditResult(this, "Selecione ao menos dois blocos válidos para girar.")
        }
        if (indices.any { !editable(blocks[it]) }) {
            return EditResult(this, "A seleção contém blocos de camadas bloqueadas.")
        }
        val bounds = indices.associateWith { blockBounds(blocks[it]) }
        val centerX = (bounds.values.minOf { it[0] } + bounds.values.maxOf { it[2] }) / 2.0
        val centerY = (bounds.values.minOf { it[1] } + bounds.values.maxOf { it[3] }) / 2.0
        val moved = blocks.mapIndexed { index, block ->
            val box = bounds[index] ?: return@mapIndexed block
            val relativeX = box[4] - centerX
            val relativeY = box[5] - centerY
            // Coordenadas da grade crescem para baixo: esta matriz gira 90° no sentido horário.
            val desiredX = centerX - relativeY
            val desiredY = centerY + relativeX
            val angle = if (block.type.circular) block.rotationDegrees
                else (block.rotationDegrees + 90.0) % 360.0
            val rotated = block.copy(rotationDegrees = angle)
            val centerWidth = if (rotated.type == BlockType.Path) rotated.w else rotated.footprintWidth
            val centerHeight = if (rotated.type == BlockType.Path) rotated.h else rotated.footprintHeight
            val rawCol = desiredX - centerWidth / 2.0
            val rawRow = desiredY - centerHeight / 2.0
            val col = floor(rawCol + 0.5).toInt()
            val row = floor(rawRow + 0.5).toInt()
            rotated.copy(
                col = col,
                row = row,
                offsetX = rawCol - col,
                offsetY = rawRow - row,
            )
        }
        return validateGroupPositions(indices, moved)
    }

    private fun nextGroupId(): String {
        val used = blocks.mapNotNull { it.groupId }.toSet()
        var index = 1
        while ("group-" + index.toString().padStart(4, '0') in used) index += 1
        return "group-" + index.toString().padStart(4, '0')
    }

    /** Agrupa dois ou mais blocos editáveis; o identificador é persistido no rascunho da fase. */
    fun groupBlocks(indices: Set<Int>): EditResult {
        if (indices.size < 2 || indices.any { it !in blocks.indices }) {
            return EditResult(this, "Selecione ao menos dois blocos válidos para agrupar.")
        }
        if (indices.any { !editable(blocks[it]) }) {
            return EditResult(this, "A seleção contém blocos de camadas bloqueadas.")
        }
        val groupId = nextGroupId()
        return EditResult(copy(blocks = blocks.mapIndexed { index, block ->
            if (index in indices) block.copy(groupId = groupId) else block
        }))
    }

    /** Remove o vínculo de grupo apenas dos blocos selecionados. */
    fun ungroupBlocks(indices: Set<Int>): EditResult {
        if (indices.isEmpty() || indices.any { it !in blocks.indices }) {
            return EditResult(this, "Selecione blocos válidos para desagrupar.")
        }
        if (indices.any { !editable(blocks[it]) }) {
            return EditResult(this, "A seleção contém blocos de camadas bloqueadas.")
        }
        if (indices.none { blocks[it].groupId != null }) {
            return EditResult(this, "A seleção não contém blocos agrupados.")
        }
        return EditResult(copy(blocks = blocks.mapIndexed { index, block ->
            if (index in indices) block.copy(groupId = null) else block
        }))
    }

    /** Duplica um conjunto de blocos como grupo, com deslocamento de uma célula. */
    fun duplicateBlocks(indices: Set<Int>): EditResult {
        if (indices.isEmpty() || indices.any { it !in blocks.indices }) {
            return EditResult(this, "Selecione blocos válidos.")
        }
        if (indices.any { !editable(blocks[it]) }) return EditResult(this, "A seleção contém blocos de camadas bloqueadas.")
        val selectedIndices = indices.sorted()
        val selectedPairs = selectedIndices.mapNotNull { index ->
            val block = blocks[index]
            block.teleporterPairId.takeIf { block.type == BlockType.Teleporter && it.isNotBlank() }
        }.toSet()
        if (selectedPairs.any { pairId ->
                blocks.indices.any { index ->
                    blocks[index].type == BlockType.Teleporter &&
                        blocks[index].teleporterPairId == pairId && index !in indices
                }
            }) {
            return EditResult(this, "Duplique os dois teletransportadores vinculados no mesmo conjunto.")
        }
        val usedGroupIds = blocks.mapNotNull { it.groupId }.toMutableSet()
        val newGroupIds = selectedIndices.mapNotNull { blocks[it].groupId }.distinct().associateWith { oldId ->
            var suffix = 1
            var candidate = "$oldId-copy-$suffix"
            while (candidate in usedGroupIds) {
                suffix += 1
                candidate = "$oldId-copy-$suffix"
            }
            usedGroupIds.add(candidate)
            candidate
        }
        val usedPairIds = blocks.mapNotNull { block ->
            block.teleporterPairId.takeIf { block.type == BlockType.Teleporter && it.isNotBlank() }
        }.toMutableSet()
        val newPairIds = selectedPairs.associateWith { oldId ->
            var suffix = 1
            var candidate = "$oldId-copy-$suffix"
            while (candidate in usedPairIds) {
                suffix += 1
                candidate = "$oldId-copy-$suffix"
            }
            usedPairIds.add(candidate)
            candidate
        }
        if (selectedIndices.any { index ->
                val block = blocks[index]
                if (block.type != BlockType.Teleporter) false
                else {
                    val targetIndex = block.targetEntityId.removePrefix("block-").toIntOrNull()?.minus(1)
                    targetIndex != null && targetIndex in blocks.indices && targetIndex !in indices
                }
            }) {
            return EditResult(this, "Duplique os dois teletransportadores vinculados no mesmo conjunto.")
        }
        val newIndexByOld = selectedIndices.withIndex().associate { it.value to (blocks.size + it.index) }
        val copies = selectedIndices.map { index ->
            val block = blocks[index]
            val targetIndex = block.targetEntityId.removePrefix("block-").toIntOrNull()?.minus(1)
            val remappedTarget = if (targetIndex != null && targetIndex in newIndexByOld) {
                "block-" + (newIndexByOld.getValue(targetIndex) + 1).toString().padStart(4, '0')
            } else block.targetEntityId
            block.copy(
                col = block.col + 1,
                row = block.row + 1,
                groupId = block.groupId?.let { newGroupIds[it] },
                teleporterPairId = block.teleporterPairId.takeIf { block.type == BlockType.Teleporter && it.isNotBlank() }
                    ?.let { newPairIds[it] } ?: block.teleporterPairId,
                targetEntityId = remappedTarget,
            )
        }
        if (blocks.size + copies.size > MAX_BLOCKS) {
            return EditResult(this, "Limite de $MAX_BLOCKS blocos por fase.")
        }
        if (copies.any {
                !insideGrid(it)
            }) {
            return EditResult(this, "Não há espaço para duplicar o grupo nessa direção.")
        }
        if (copies.any { blocksMarker(it) }) {
            return EditResult(this, "A cópia do grupo cobriria A ou B.")
        }
        val stationary = blocks.filterIndexed { index, _ -> index !in indices }
        if (copies.indices.any { i ->
                (i + 1 until copies.size).any { j -> overlaps(copies[i], copies[j]) }
            } || copies.any { block ->
                stationary.any { overlaps(block, it) } ||
                    indices.any { index -> overlaps(block, blocks[index]) }
            }) {
            return EditResult(this, "Não há espaço livre para duplicar o grupo.")
        }
        return EditResult(copy(blocks = blocks + copies))
    }

    fun removeBlocks(indices: Set<Int>): EditResult {
        if (indices.isEmpty() || indices.any { it !in blocks.indices }) {
            return EditResult(this, "Selecione blocos válidos.")
        }
        if (indices.any { !editable(blocks[it]) }) return EditResult(this, "A seleção contém blocos de camadas bloqueadas.")
        val remainingIndices = blocks.indices.filterNot { it in indices }
        val newIndexByOld = remainingIndices.withIndex().associate { it.value to it.index }
        fun remapReference(reference: String?): String? {
            if (reference.isNullOrBlank() || !reference.startsWith("block-")) return reference
            val oldIndex = reference.removePrefix("block-").toIntOrNull()?.minus(1) ?: return reference
            if (oldIndex !in blocks.indices || oldIndex in indices) return "__missing__:$reference"
            val newIndex = newIndexByOld[oldIndex] ?: return "__missing__:$reference"
            return "block-" + (newIndex + 1).toString().padStart(4, '0')
        }
        val remaining = remainingIndices.map { oldIndex ->
            val block = blocks[oldIndex]
            block.copy(
                targetEntityId = remapReference(block.targetEntityId).orEmpty(),
                guardTargetId = remapReference(block.guardTargetId).orEmpty(),
                rules = block.rules.map { rule ->
                    rule.copy(
                        condition = rule.condition.copy(
                            targetEntityId = remapReference(rule.condition.targetEntityId),
                            sourceEntityId = remapReference(rule.condition.sourceEntityId),
                        ),
                        actions = rule.actions.map { action ->
                            action.copy(targetEntityId = remapReference(action.targetEntityId))
                        },
                    )
                },
            )
        }
        return EditResult(copy(blocks = remaining))
    }

    /** Insere um prefab no ponto âncora, mantendo offsets, camadas ativas e grupos internos. */
    fun insertPrefab(prefabBlocks: List<GridBlock>, anchor: Cell): EditResult {
        if (prefabBlocks.isEmpty()) return EditResult(this, "O modelo não contém blocos.")
        if (!contains(anchor)) return EditResult(this, "O ponto de inserção está fora da grade.")
        val minCol = prefabBlocks.minOf { it.col }
        val minRow = prefabBlocks.minOf { it.row }
        return pasteBlocks(prefabBlocks, anchor.col - minCol, anchor.row - minRow)
    }

    /** Cola uma cópia do conjunto capturado, preservando a disposição e a rotação. */
    fun pasteBlocks(copied: List<GridBlock>, deltaCol: Int = 1, deltaRow: Int = 1): EditResult {
        if (copied.isEmpty()) return EditResult(this, "A área de transferência está vazia.")
        val active = layer(activeLayerId) ?: return EditResult(this, "Selecione uma camada válida.")
        if (active.locked) return EditResult(this, "A camada ativa está bloqueada.")
        if (!active.visible) return EditResult(this, "A camada ativa está oculta.")
        val copiedPairCounts = copied.filter { it.type == BlockType.Teleporter && it.teleporterPairId.isNotBlank() }
            .groupingBy { it.teleporterPairId }.eachCount()
        if (copiedPairCounts.values.any { it != 2 }) {
            return EditResult(this, "O modelo precisa conter os dois teletransportadores de cada par.")
        }
        if (copied.any { it.type == BlockType.Teleporter && it.targetEntityId.isNotBlank() }) {
            return EditResult(this, "Vínculos diretos de teletransportadores não podem ser colados sem o par completo.")
        }
        val usedGroupIds = blocks.mapNotNull { it.groupId }.toMutableSet()
        val groupIdMap = copied.mapNotNull { it.groupId }.distinct().associateWith { oldId ->
            var suffix = 1
            var candidate = "$oldId-copy-$suffix"
            while (candidate in usedGroupIds) {
                suffix += 1
                candidate = "$oldId-copy-$suffix"
            }
            usedGroupIds.add(candidate)
            candidate
        }
        val usedPairIds = blocks.mapNotNull { it.teleporterPairId.takeIf(String::isNotBlank) }.toMutableSet()
        val pairIdMap = copied.mapNotNull { it.teleporterPairId.takeIf(String::isNotBlank) }.distinct().associateWith { oldId ->
            var suffix = 1
            var candidate = "$oldId-copy-$suffix"
            while (candidate in usedPairIds) {
                suffix += 1
                candidate = "$oldId-copy-$suffix"
            }
            usedPairIds.add(candidate)
            candidate
        }
        val pasted = copied.map { block ->
            block.copy(
                col = block.col + deltaCol,
                row = block.row + deltaRow,
                layerId = activeLayerId,
                groupId = block.groupId?.let { groupIdMap[it] },
                teleporterPairId = block.teleporterPairId.takeIf(String::isNotBlank)
                    ?.let { pairIdMap[it] } ?: "",
            )
        }
        if (blocks.size + pasted.size > MAX_BLOCKS) {
            return EditResult(this, "Limite de $MAX_BLOCKS blocos por fase.")
        }
        if (pasted.any {
                !insideGrid(it)
            }) {
            return EditResult(this, "A cópia ultrapassaria os limites da grade.")
        }
        if (pasted.any { blocksMarker(it) }) {
            return EditResult(this, "A cópia cobriria o ponto A ou B.")
        }
        if (pasted.indices.any { i ->
                (i + 1 until pasted.size).any { j -> overlaps(pasted[i], pasted[j]) }
            } || pasted.any { block -> blocks.any { overlaps(block, it) } }) {
            return EditResult(this, "Não há espaço livre para colar o conjunto.")
        }
        return EditResult(copy(blocks = blocks + pasted))
    }



    /** Cria um vínculo recíproco por ID entre dois teletransportadores ainda não vinculados. */
    fun linkTeleporters(firstIndex: Int, secondIndex: Int): EditResult {
        if (firstIndex == secondIndex) return EditResult(this, "Escolha dois teletransportadores diferentes.")
        val first = blocks.getOrNull(firstIndex) ?: return EditResult(this, "Teletransportador de origem inválido.")
        val second = blocks.getOrNull(secondIndex) ?: return EditResult(this, "Teletransportador de destino inválido.")
        if (first.type != BlockType.Teleporter || second.type != BlockType.Teleporter) {
            return EditResult(this, "Os dois elementos precisam ser teletransportadores.")
        }
        if (!editable(first) || !editable(second)) return EditResult(this, "Os teletransportadores pertencem a uma camada bloqueada.")
        if (first.teleporterPairId.isNotBlank() || second.teleporterPairId.isNotBlank() ||
            first.targetEntityId.isNotBlank() || second.targetEntityId.isNotBlank()) {
            return EditResult(this, "Desvincule os destinos atuais antes de criar um novo par.")
        }
        fun entityId(index: Int) = "block-" + (index + 1).toString().padStart(4, '0')
        val updated = blocks.toMutableList()
        updated[firstIndex] = first.copy(targetEntityId = entityId(secondIndex))
        updated[secondIndex] = second.copy(targetEntityId = entityId(firstIndex))
        return EditResult(copy(blocks = updated))
    }

    /** Remove o vínculo direto recíproco, se ele ainda apontar de volta. */
    fun unlinkTeleporter(index: Int): EditResult {
        val current = blocks.getOrNull(index) ?: return EditResult(this, "Selecione um teletransportador válido.")
        if (current.type != BlockType.Teleporter) return EditResult(this, "O elemento selecionado não é um teletransportador.")
        if (!editable(current)) return EditResult(this, "O teletransportador pertence a uma camada bloqueada.")
        val targetIndex = current.targetEntityId.removePrefix("block-").toIntOrNull()?.minus(1)
        val updated = blocks.toMutableList()
        updated[index] = current.copy(targetEntityId = "")
        if (targetIndex != null && targetIndex in updated.indices) {
            val target = updated[targetIndex]
            val currentId = "block-" + (index + 1).toString().padStart(4, '0')
            if (target.type == BlockType.Teleporter && target.targetEntityId == currentId && editable(target)) {
                updated[targetIndex] = target.copy(targetEntityId = "")
            }
        }
        return EditResult(copy(blocks = updated))
    }

    /** Atualiza tipo e dimensões de um bloco sem invalidar a fase. */
    fun updateBlock(
        index: Int, type: BlockType, width: Int, height: Int,
        rotationDegrees: Double? = null,
        offsetX: Double? = null,
        offsetY: Double? = null,
        keyId: String? = null,
        doorOpen: Boolean? = null,
        dangerous: Boolean? = null,
        cooldownSteps: Int? = null,
        autoPickup: Boolean? = null,
        maximumImpulse: Double? = null,
        teleporterPairId: String? = null,
        route: List<Cell>? = null,
        speed: Double? = null,
        loop: Boolean? = null,
        radius: Double? = null,
        damage: Double? = null,
        triggerMode: String? = null,
        triggerRange: Double? = null,
        delaySeconds: Double? = null,
        behavior: String? = null,
        targetEntityId: String? = null,
        guardTargetId: String? = null,
        detectionRange: Double? = null,
        fovDegrees: Double? = null,
        guardRadius: Double? = null,
        objective: String? = null,
        thickness: Double? = null,
        color: String? = null,
        rules: List<EditorScenarioRule>? = null,
    ): EditResult {
        val block = blocks.getOrNull(index) ?: return EditResult(this, "Selecione um bloco válido.")
        if (!editable(block)) return EditResult(this, "O bloco pertence a uma camada bloqueada.")
        if (width < 1 || height < 1 || width > MAX_SIDE || height > MAX_SIDE) {
            return EditResult(this, "Largura e altura devem ficar entre 1 e $MAX_SIDE.")
        }
        val angle = if (type.circular) 0.0 else (rotationDegrees ?: block.rotationDegrees)
        if (!angle.isFinite() || angle < 0.0 || angle >= 360.0) {
            return EditResult(this, "A rotação deve ficar entre 0° e menos de 360°.")
        }
        val nextX = offsetX ?: block.offsetX
        val nextY = offsetY ?: block.offsetY
        if (!nextX.isFinite() || nextX < -0.5 || nextX >= 0.5 ||
            !nextY.isFinite() || nextY < -0.5 || nextY >= 0.5) {
            return EditResult(this, "O deslocamento deve ficar entre -0,5 e menos de 0,5 célula.")
        }
        val nextKeyId = keyId ?: if (type == BlockType.Key && block.type != BlockType.Key) "main-key" else block.keyId
        if (type == BlockType.Key && nextKeyId.isBlank()) {
            return EditResult(this, "A chave precisa de um identificador.")
        }
        val nextRoute = if (type == BlockType.MovingObstacle || type == BlockType.Enemy) route ?: block.route else emptyList()
        val nextSpeed = if (type == BlockType.MovingObstacle || type == BlockType.Enemy) speed ?: block.speed else 1.0
        val nextLoop = if (type == BlockType.MovingObstacle || type == BlockType.Enemy) loop ?: block.loop else false
        if (!nextSpeed.isFinite() || nextSpeed < 0.0) {
            return EditResult(this, "A velocidade deve ser finita e não negativa.")
        }
        if (type == BlockType.MovingObstacle) {
            if (nextRoute.size < 2 || nextRoute.distinct().size < 2) {
                return EditResult(this, "A rota do obstáculo móvel precisa de pelo menos dois pontos diferentes.")
            }
            if (nextRoute.any { !contains(it) }) {
                return EditResult(this, "Todos os pontos da rota precisam ficar dentro da grade.")
            }
            val routeRadians = Math.toRadians(angle)
            val routeHalfX = (width * abs(cos(routeRadians)) + height * abs(sin(routeRadians))) / 2.0
            val routeHalfY = (width * abs(sin(routeRadians)) + height * abs(cos(routeRadians))) / 2.0
            if (nextRoute.any { point ->
                    val x = point.col + 0.5
                    val y = rows - point.row - 0.5
                    x < routeHalfX - 1e-9 || y < routeHalfY - 1e-9 ||
                        x > cols - routeHalfX + 1e-9 || y > rows - routeHalfY + 1e-9
                }) {
                return EditResult(this, "A rota ultrapassaria os limites seguros do obstáculo móvel.")
            }
        }
        val defaultRadius = when (type) {
            BlockType.Trap -> maxOf(0.5, minOf(width, height) / 2.0)
            BlockType.Hazard, BlockType.SafeZone -> maxOf(0.75, minOf(width, height) / 2.0)
            BlockType.Enemy -> 0.4
            else -> null
        }
        val nextRadiusOverride = when (type) {
            BlockType.Trap, BlockType.Hazard, BlockType.SafeZone, BlockType.Enemy ->
                radius ?: if (type == block.type) block.radiusOverride else null
            else -> null
        }
        val nextRadius = nextRadiusOverride ?: defaultRadius
        val nextDamage = if (type == BlockType.Trap || type == BlockType.Hazard) damage ?: block.damage else 1.0
        val nextTrigger = if (type == BlockType.Trap || type == BlockType.Hazard) triggerMode ?: block.triggerMode else "contact"
        val nextTriggerRange = if (type == BlockType.Trap || type == BlockType.Hazard) triggerRange ?: block.triggerRange else 1.0
        val nextDelay = if (type == BlockType.Trap || type == BlockType.Hazard) delaySeconds ?: block.delaySeconds else 1.0
        if (type == BlockType.Trap || type == BlockType.Hazard) {
            if (nextRadius == null || !nextRadius.isFinite() || nextRadius <= 0.0) {
                return EditResult(this, "O raio deve ser positivo e finito.")
            }
            if (!nextDamage.isFinite() || nextDamage < 0.0) {
                return EditResult(this, "O dano deve ser finito e não negativo.")
            }
            if (nextTrigger !in setOf("contact", "proximity", "timed")) {
                return EditResult(this, "O acionamento deve ser contato, proximidade ou temporizado.")
            }
            if (!nextTriggerRange.isFinite() || nextTriggerRange < 0.0 ||
                !nextDelay.isFinite() || nextDelay < 0.0) {
                return EditResult(this, "Alcance e atraso devem ser finitos e não negativos.")
            }
        }
        if (type == BlockType.SafeZone && (nextRadius == null || !nextRadius.isFinite() || nextRadius <= 0.0)) {
            return EditResult(this, "O raio da zona segura deve ser positivo e finito.")
        }
        val nextBehavior = if (type == BlockType.Enemy) behavior ?: block.behavior else "patrol"
        val nextTargetId = if (type == BlockType.Enemy || type == BlockType.Teleporter) (targetEntityId ?: block.targetEntityId).trim() else ""
        val nextGuardTargetId = if (type == BlockType.Enemy) (guardTargetId ?: block.guardTargetId).trim() else ""
        val nextDetectionRange = if (type == BlockType.Enemy) detectionRange ?: block.detectionRange else 5.0
        val nextFov = if (type == BlockType.Enemy) fovDegrees ?: block.fovDegrees else 360.0
        val nextGuardRadius = if (type == BlockType.Enemy) guardRadius ?: block.guardRadius else 2.0
        val nextObjective = if (type == BlockType.Enemy) (objective ?: block.objective).trim() else "protect"
        val nextThickness = if (type == BlockType.Path) thickness ?: if (block.type == BlockType.Path) block.thickness else 0.25 else 0.25
        if (!nextThickness.isFinite() || nextThickness <= 0.0) {
            return EditResult(this, "A espessura do caminho deve ser positiva e finita.")
        }
        val nextColor = if (type == BlockType.Floor || type == BlockType.Path) {
            (color ?: if (block.type == type) block.colorOverride else null)?.lowercase()
        } else null
        if (nextColor != null && !Regex("^#[0-9a-f]{6}$").matches(nextColor)) {
            return EditResult(this, "A cor deve usar o formato hexadecimal #RRGGBB.")
        }
        if (type == BlockType.Enemy) {
            if (nextBehavior !in setOf("patrol", "pursue", "guard")) {
                return EditResult(this, "Comportamento inválido: use patrulha, perseguir ou proteger.")
            }
            if (nextBehavior == "patrol" && (nextRoute.size < 2 || nextRoute.distinct().size < 2)) {
                return EditResult(this, "A patrulha precisa de pelo menos dois pontos diferentes.")
            }
            if (nextBehavior != "patrol" && nextRoute.isNotEmpty() &&
                (nextRoute.size < 2 || nextRoute.distinct().size < 2)) {
                return EditResult(this, "A rota alternativa precisa de pelo menos dois pontos diferentes.")
            }
            if (nextBehavior == "pursue" && nextTargetId.isBlank()) {
                return EditResult(this, "Informe o ID do alvo a perseguir.")
            }
            if (nextBehavior == "guard" && (nextTargetId.isBlank() || nextGuardTargetId.isBlank())) {
                return EditResult(this, "Informe o alvo e o objeto que o inimigo deve proteger.")
            }
            if (nextRadius == null || !nextRadius.isFinite() || nextRadius <= 0.0 ||
                !nextSpeed.isFinite() || nextSpeed < 0.0 ||
                !nextDetectionRange.isFinite() || nextDetectionRange < 0.0 ||
                !nextFov.isFinite() || nextFov !in 0.0..360.0 ||
                !nextGuardRadius.isFinite() || nextGuardRadius < 0.0 || nextObjective.isBlank()) {
                return EditResult(this, "Raio, velocidade, alcance, campo de visão ou objetivo inválido.")
            }
            if (nextRoute.any { !contains(it) }) {
                return EditResult(this, "Todos os pontos da rota do inimigo precisam ficar dentro da grade.")
            }
            if (nextRoute.any { point ->
                    val x = point.col + 0.5
                    val y = rows - point.row - 0.5
                    x < nextRadius - 1e-9 || y < nextRadius - 1e-9 ||
                        x > cols - nextRadius + 1e-9 || y > rows - nextRadius + 1e-9
                }) {
                return EditResult(this, "A rota do inimigo ultrapassaria os limites seguros do mundo.")
            }
        }
        val updated = block.copy(
            type = type, w = width, h = height, rotationDegrees = angle, offsetX = nextX, offsetY = nextY,
            keyId = nextKeyId,
            doorOpen = doorOpen ?: block.doorOpen,
            dangerous = dangerous ?: block.dangerous,
            cooldownSteps = cooldownSteps ?: block.cooldownSteps,
            autoPickup = autoPickup ?: block.autoPickup,
            maximumImpulse = maximumImpulse ?: block.maximumImpulse,
            teleporterPairId = (teleporterPairId ?: block.teleporterPairId).trim(),
            route = nextRoute, speed = nextSpeed, loop = nextLoop,
            radiusOverride = nextRadiusOverride, damage = nextDamage, triggerMode = nextTrigger,
            triggerRange = nextTriggerRange, delaySeconds = nextDelay,
            behavior = nextBehavior, targetEntityId = nextTargetId, guardTargetId = nextGuardTargetId,
            detectionRange = nextDetectionRange, fovDegrees = nextFov, guardRadius = nextGuardRadius,
            objective = nextObjective,
            thickness = nextThickness,
            colorOverride = nextColor,
            rules = rules ?: block.rules,
        )
        val radians = Math.toRadians(angle)
        val physicalWidth = if (updated.type == BlockType.Path) updated.physicalWidth else width.toDouble()
        val physicalHeight = if (updated.type == BlockType.Path) updated.physicalHeight else height.toDouble()
        val halfX = if (updated.type.circular) updated.radius else
            (physicalWidth * abs(cos(radians)) + physicalHeight * abs(sin(radians))) / 2.0
        val halfY = if (updated.type.circular) updated.radius else
            (physicalWidth * abs(sin(radians)) + physicalHeight * abs(cos(radians))) / 2.0
        val centerWidth = if (updated.type == BlockType.Path) width else updated.footprintWidth
        val centerHeight = if (updated.type == BlockType.Path) height else updated.footprintHeight
        val centerX = updated.col + centerWidth / 2.0 + nextX
        val centerY = updated.row + centerHeight / 2.0 + nextY
        if (centerX - halfX < -1e-9 || centerY - halfY < -1e-9 ||
            centerX + halfX > cols + 1e-9 || centerY + halfY > rows + 1e-9
        ) {
            return EditResult(this, "As dimensões ultrapassariam os limites da grade.")
        }
        if (blocksMarker(updated)) {
            return EditResult(this, "O bloco não pode cobrir A ou B.")
        }
        val others = blocks.filterIndexed { i, _ -> i != index }
        if (others.any { other -> overlaps(updated, other) }) {
            return EditResult(this, "As dimensões sobreporiam outro bloco.")
        }
        return EditResult(copy(blocks = blocks.mapIndexed { i, item -> if (i == index) updated else item }))
    }

    fun removeBlock(index: Int): EditResult {
        if (index !in blocks.indices) return EditResult(this, "Selecione um bloco válido.")
        if (!editable(blocks[index])) return EditResult(this, "O bloco pertence a uma camada bloqueada.")
        return EditResult(copy(blocks = blocks.filterIndexed { i, _ -> i != index }))
    }

    /** Apaga A/B se estiverem no quadrado; senão, o bloco mais recente que o cobre. */
    fun erase(cell: Cell): EditorDraft = when {
        start == cell && editableDefaultLayer() -> copy(start = null)
        goal == cell && editableDefaultLayer() -> copy(goal = null)
        start == cell || goal == cell -> this
        else -> blocks.indexOfLast { it.covers(cell) && isVisible(it) && editable(it) }.let { index ->
            if (index < 0) this else copy(blocks = blocks.filterIndexed { i, _ -> i != index })
        }
    }

    private fun editableDefaultLayer(): Boolean =
        layer("default")?.let { it.visible && !it.locked } == true

    /** Pendências que impedem salvar/testar. [ReadinessIssue.blockIndex] aponta o bloco com problema, quando houver. */
    fun readinessIssues(): List<ReadinessIssue> = buildList {
        if (start == null) add(ReadinessIssue(null, "Falta definir o ponto de partida (A)."))
        if (goal == null) add(ReadinessIssue(null, "Falta definir o ponto de chegada (B)."))
        if (name.isBlank()) add(ReadinessIssue(null, "A fase precisa de um nome."))
        blocks.forEachIndexed { index, block ->
            val label = "${index + 1}. ${block.type.label}"
            val validRoute = block.route.size >= 2 && block.route.distinct().size >= 2
            if (block.type == BlockType.Door || block.type == BlockType.Key) {
                val keyId = block.keyId.trim()
                val matchingKeys = blocks.withIndex().filter {
                    it.value.type == BlockType.Key && it.value.keyId.trim() == keyId
                }
                val matchingDoors = blocks.withIndex().filter {
                    it.value.type == BlockType.Door && it.value.keyId.trim() == keyId
                }
                when {
                    keyId.isBlank() -> add(ReadinessIssue(index, "$label: informe um identificador de chave."))
                    block.type == BlockType.Door && matchingKeys.size != 1 ->
                        add(ReadinessIssue(index, "$label: precisa de exatamente uma chave com o mesmo identificador."))
                    block.type == BlockType.Key && matchingDoors.size != 1 ->
                        add(ReadinessIssue(index, "$label: precisa de exatamente uma porta com o mesmo identificador."))
                }
            }
            when (block.type) {
                BlockType.MovingObstacle ->
                    if (!validRoute) add(ReadinessIssue(index, "$label: falta a rota (pelo menos 2 pontos diferentes).", needsRoute = true))
                BlockType.Enemy -> when (block.behavior) {
                    "patrol" ->
                        if (!validRoute) add(ReadinessIssue(index, "$label: patrulha precisa de rota (pelo menos 2 pontos diferentes).", needsRoute = true))
                    "pursue" ->
                        if (block.targetEntityId.isBlank()) add(ReadinessIssue(index, "$label: perseguir precisa de um ID de alvo."))
                    "guard" -> {
                        if (block.targetEntityId.isBlank()) add(ReadinessIssue(index, "$label: proteger precisa de um ID de alvo."))
                        if (block.guardTargetId.isBlank()) add(ReadinessIssue(index, "$label: proteger precisa do ID do objeto protegido."))
                    }
                    else -> add(ReadinessIssue(index, "$label: comportamento desconhecido."))
                }
                else -> Unit
            }
        }
    }

    val isReady: Boolean get() = readinessIssues().isEmpty()

    /** Corpo de `phases.create_from_grid`; a gravação de fase ainda exige [isReady]. Para exportar prefabs, A/B ausentes usam âncoras neutras. */
    fun toParams(): JSONObject = JSONObject()
        .put("name", name.trim()).put("cols", cols).put("rows", rows)
        .put("active_layer_id", activeLayerId)
        .put("overwrite", overwriteExisting)
        .also { if (!phaseId.isNullOrBlank()) it.put("phase_id", phaseId) }
        .put("start", JSONObject().put("col", start?.col ?: 0).put("row", start?.row ?: 0))
        .put("goal", JSONObject().put("col", goal?.col ?: cols - 1).put("row", goal?.row ?: rows - 1))
        .put(
            "layers",
            JSONArray().also { array ->
                layers.sortedBy { it.order }.forEach { layer ->
                    array.put(JSONObject()
                        .put("layer_id", layer.id).put("name", layer.name)
                        .put("order", layer.order).put("visible", layer.visible)
                        .put("locked", layer.locked))
                }
            },
        )
        .put(
            "blocks",
            JSONArray().also { array ->
                blocks.forEach {
                    val properties = JSONObject()
                    when (it.type) {
                        BlockType.Key -> properties.put("key_id", it.keyId)
                        BlockType.Door -> properties.put("key_id", it.keyId).put("is_open", it.doorOpen)
                        BlockType.Teleporter -> {
                            properties.put("dangerous", it.dangerous).put("cooldown_steps", it.cooldownSteps)
                            if (it.teleporterPairId.isNotBlank()) properties.put("pair_id", it.teleporterPairId)
                            if (it.targetEntityId.isNotBlank()) properties.put("target_entity_id", it.targetEntityId)
                        }
                        BlockType.Crate -> properties.put("auto_pickup", it.autoPickup).put("maximum_impulse", it.maximumImpulse)
                        BlockType.Trap, BlockType.Hazard -> {
                            if (it.radiusOverride != null) properties.put("radius", it.radiusOverride)
                            properties.put("damage", it.damage).put("trigger", it.triggerMode)
                                .put("trigger_range", it.triggerRange).put("delay_seconds", it.delaySeconds)
                        }
                        BlockType.SafeZone -> if (it.radiusOverride != null) {
                            properties.put("radius", it.radiusOverride)
                        }
                        BlockType.Floor -> if (it.colorOverride != null) properties.put("color", it.colorOverride)
                        BlockType.Path -> {
                            properties.put("thickness", it.thickness)
                            if (it.colorOverride != null) properties.put("color", it.colorOverride)
                        }
                        BlockType.Enemy -> {
                            if (it.radiusOverride != null) properties.put("radius", it.radiusOverride)
                            properties.put("behavior", it.behavior)
                                .put("speed", it.speed).put("detection_range", it.detectionRange)
                                .put("fov_degrees", it.fovDegrees).put("guard_radius", it.guardRadius)
                                .put("objective", it.objective).put("loop", it.loop)
                                .put("route", JSONArray().also { routeArray ->
                                    it.route.forEach { cell -> routeArray.put(JSONObject()
                                        .put("x", cell.col + 0.5).put("y", rows - cell.row - 0.5)) }
                                })
                            if (it.targetEntityId.isNotBlank()) properties.put("target_entity_id", it.targetEntityId)
                            if (it.guardTargetId.isNotBlank()) properties.put("guard_target_id", it.guardTargetId)
                        }
                        BlockType.MovingObstacle -> {
                            properties.put("speed", it.speed).put("loop", it.loop)
                            properties.put("route", JSONArray().also { routeArray ->
                                it.route.forEach { cell ->
                                    routeArray.put(JSONObject()
                                        .put("x", cell.col + 0.5)
                                        .put("y", rows - cell.row - 0.5))
                                }
                            })
                        }
                        else -> Unit
                    }
                    val blockJson = JSONObject()
                        .put("type", it.type.wire).put("col", it.col).put("row", it.row)
                        .put("w", it.w).put("h", it.h)
                        .put("rotation_degrees", it.rotationDegrees).put("layer_id", it.layerId)
                        .put("offset_x", it.offsetX).put("offset_y", it.offsetY)
                        .put("properties", properties)
                    if (it.groupId != null) blockJson.put("group_id", it.groupId)
                    if (it.rules.isNotEmpty()) {
                        properties.put("rules", JSONArray().also { ruleArray ->
                            it.rules.forEach { ruleArray.put(it.toJson()) }
                        })
                    }
                    array.put(blockJson)
                }
            },
        )

    companion object {
        /** Reconstrói um rascunho persistido em metadata.grid_editor, mantendo todos os detalhes editáveis. */
        fun fromParams(params: JSONObject): EditorDraft {
            val cols = params.getInt("cols")
            val rows = params.getInt("rows")
            fun readCell(key: String): Cell {
                val cell = params.getJSONObject(key)
                return Cell(cell.getInt("col"), cell.getInt("row"))
            }
            val layerArray = params.optJSONArray("layers") ?: JSONArray()
            val layers = if (layerArray.length() == 0) {
                listOf(EditorLayer("default", "Principal"))
            } else List(layerArray.length()) { index ->
                val item = layerArray.getJSONObject(index)
                EditorLayer(
                    id = item.getString("layer_id"),
                    name = item.getString("name"),
                    order = item.optInt("order", index),
                    visible = item.optBoolean("visible", true),
                    locked = item.optBoolean("locked", false),
                )
            }
            val blockArray = params.optJSONArray("blocks") ?: JSONArray()
            val blocks = List(blockArray.length()) { index ->
                val item = blockArray.getJSONObject(index)
                val type = BlockType.values().firstOrNull { it.wire == item.getString("type") }
                    ?: throw IllegalArgumentException("Tipo de bloco desconhecido: ${item.getString("type")}")
                GridBlock(
                    type = type,
                    col = item.getInt("col"),
                    row = item.getInt("row"),
                    w = item.getInt("w"),
                    h = item.getInt("h"),
                    rotationDegrees = item.optDouble("rotation_degrees", 0.0),
                    layerId = item.optString("layer_id", "default"),
                    groupId = item.optString("group_id").takeIf { it.isNotBlank() },
                    rules = parseEditorRules(item.optJSONObject("properties")?.optJSONArray("rules")),
                    offsetX = item.optDouble("offset_x", 0.0),
                    offsetY = item.optDouble("offset_y", 0.0),
                    keyId = item.optJSONObject("properties")?.optString("key_id")
                        ?: if (type == BlockType.Key) "main-key" else "",
                    doorOpen = item.optJSONObject("properties")?.optBoolean("is_open", false) ?: false,
                    dangerous = item.optJSONObject("properties")?.optBoolean("dangerous", false) ?: false,
                    cooldownSteps = item.optJSONObject("properties")?.optInt("cooldown_steps", 1) ?: 1,
                    autoPickup = item.optJSONObject("properties")?.optBoolean("auto_pickup", false) ?: false,
                    maximumImpulse = item.optJSONObject("properties")?.optDouble("maximum_impulse", 5.0) ?: 5.0,
                    teleporterPairId = item.optJSONObject("properties")?.optString("pair_id", "") ?: "",
                    route = item.optJSONObject("properties")?.optJSONArray("route")?.let { routeArray ->
                        List(routeArray.length()) { routeIndex ->
                            val point = routeArray.getJSONObject(routeIndex)
                            val x = point.getDouble("x")
                            val y = point.getDouble("y")
                            require(x.isFinite() && y.isFinite()) { "Ponto da rota inválido." }
                            Cell(floor(x).toInt(), floor(rows - y).toInt())
                        }
                    } ?: emptyList(),
                    speed = item.optJSONObject("properties")?.optDouble("speed", 1.0) ?: 1.0,
                    loop = item.optJSONObject("properties")?.optBoolean("loop", false) ?: false,
                    radiusOverride = item.optJSONObject("properties")?.let { properties ->
                        if (properties.has("radius")) properties.optDouble("radius") else null
                    },
                    damage = item.optJSONObject("properties")?.optDouble("damage", 1.0) ?: 1.0,
                    triggerMode = item.optJSONObject("properties")?.optString("trigger", "contact") ?: "contact",
                    triggerRange = item.optJSONObject("properties")?.optDouble("trigger_range", 1.0) ?: 1.0,
                    delaySeconds = item.optJSONObject("properties")?.optDouble("delay_seconds", 1.0) ?: 1.0,
                    behavior = item.optJSONObject("properties")?.optString("behavior", "patrol") ?: "patrol",
                    targetEntityId = item.optJSONObject("properties")?.optString("target_entity_id", "") ?: "",
                    guardTargetId = item.optJSONObject("properties")?.optString("guard_target_id", "") ?: "",
                    detectionRange = item.optJSONObject("properties")?.optDouble("detection_range", 5.0) ?: 5.0,
                    fovDegrees = item.optJSONObject("properties")?.optDouble("fov_degrees", 360.0) ?: 360.0,
                    guardRadius = item.optJSONObject("properties")?.optDouble("guard_radius", 2.0) ?: 2.0,
                    objective = item.optJSONObject("properties")?.optString("objective", "protect") ?: "protect",
                    thickness = item.optJSONObject("properties")?.optDouble("thickness", 0.25) ?: 0.25,
                    colorOverride = item.optJSONObject("properties")?.optString("color")?.takeIf { it.isNotBlank() },
                )
            }
            val activeLayer = params.optString("active_layer_id", "default")
            require(layers.any { it.id == activeLayer }) { "Camada ativa inexistente no rascunho salvo." }
            return EditorDraft(
                name = params.getString("name"),
                cols = cols,
                rows = rows,
                start = readCell("start"),
                goal = readCell("goal"),
                blocks = blocks,
                layers = layers,
                activeLayerId = activeLayer,
                phaseId = params.optString("phase_id").takeIf { it.isNotBlank() },
                overwriteExisting = params.optBoolean("overwrite", params.optString("phase_id").isNotBlank()),
            )
        }

        const val MAX_SIDE = 1000
        const val MAX_BLOCKS = 5000
        /** Tamanhos oferecidos no menu inicial (quadrados por lado). */
        val PRESETS = listOf(10, 20, 50, 100, 400)
    }
}

package com.neurallinkgame.app.ui
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.sin

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items as gridItems
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.neurallinkgame.app.ElementDefinitionInfo
import com.neurallinkgame.app.PrefabSummary
import com.neurallinkgame.app.editor.BlockType
import com.neurallinkgame.app.editor.Cell
import com.neurallinkgame.app.editor.EditResult
import com.neurallinkgame.app.editor.EditorDraft
import com.neurallinkgame.app.editor.EditorRuleAction
import com.neurallinkgame.app.editor.EditorRuleCondition
import com.neurallinkgame.app.editor.EditorScenarioRule
import com.neurallinkgame.app.editor.GridBlock
import com.neurallinkgame.app.editor.GridCellSelection
import kotlin.math.ceil
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min

/** Ferramentas do editor. `Mover` arrasta e dá zoom com pinça; as demais editam a grade. */
private enum class SelectedPoint(val label: String) { Start("Ponto A"), Goal("Ponto B") }
private enum class SensorEditMode { Range, FieldOfView }
private data class HierarchyRow(
    val key: String,
    val groupId: String? = null,
    val blockIndex: Int? = null,
    val members: List<Int> = emptyList(),
)

private enum class Tool(val label: String) {
    Move("✋ Mover"), Select("Objetos"), SelectCells("Células"), Sensor("Sensor"), Start("A  Partida"), Goal("B  Chegada"),
    Floor("Piso"), Path("Caminho"), Route("Editar rota"), Wall("Parede"), Obstacle("Obstáculo"), Platform("Plataforma"),
    Trap("Armadilha"), Hazard("Perigo"), SafeZone("Zona segura"), Key("Chave"), Door("Porta"),
    Teleporter("Teletransporte"), Crate("Caixa"), MovingObstacle("Obstáculo móvel"), Enemy("Inimigo"), Erase("Borracha"),
}

private fun Tool.previewColor(): Color = when (this) {
    Tool.Start -> Color(0xFF35C6F4)
    Tool.Goal -> Color(0xFF64C56A)
    Tool.Floor -> Color(0xFF39434F)
    Tool.Path -> Color(0xFF596675)
    Tool.Route, Tool.Sensor -> Color(0xFF35C6F4)
    Tool.Wall -> Color(0xFF7D8794)
    Tool.Obstacle -> Color(0xFF8A6D4B)
    Tool.Platform -> Color(0xFF648A9A)
    Tool.Trap -> Color(0xFFBD594E)
    Tool.Hazard -> Color(0xFFA94343)
    Tool.SafeZone -> Color(0xFF438B70)
    Tool.Key -> Color(0xFFD4B84C)
    Tool.Door -> Color(0xFF9A8050)
    Tool.Teleporter -> Color(0xFF8B68BD)
    Tool.Crate -> Color(0xFF9A7656)
    Tool.MovingObstacle -> Color(0xFFB18A4A)
    Tool.Enemy -> Color(0xFFB84C54)
    else -> Color(0xFF8A929C)
}

private fun Tool.previewGlyph(): String = when (this) {
    Tool.Start, Tool.Goal, Tool.Trap, Tool.Hazard, Tool.SafeZone, Tool.Key, Tool.Teleporter, Tool.Enemy -> "●"
    Tool.Path -> "━"
    Tool.Route -> "↝"
    Tool.Sensor -> "◎"
    Tool.Erase -> "⌫"
    Tool.Select -> "▣"
    Tool.SelectCells -> "▦"
    Tool.Move -> "✋"
    else -> "■"
}
private fun parseEditorColor(hex: String?, fallback: Color): Color {
    val value = hex?.removePrefix("#") ?: return fallback
    if (!Regex("^[0-9A-Fa-f]{6}$").matches(value)) return fallback
    val rgb = value.toLong(16)
    return Color(((rgb shr 16) and 0xFF).toFloat() / 255f, ((rgb shr 8) and 0xFF).toFloat() / 255f, (rgb and 0xFF).toFloat() / 255f)
}

private fun parseRouteCells(text: String): List<Cell>? {
    if (text.isBlank()) return emptyList()
    val points = text.split(';').map { it.trim() }.filter { it.isNotEmpty() }
    val result = ArrayList<Cell>(points.size)
    for (point in points) {
        val coordinates = point.split(',')
        if (coordinates.size != 2) return null
        val col = coordinates[0].trim().toIntOrNull() ?: return null
        val row = coordinates[1].trim().toIntOrNull() ?: return null
        if (col < 1 || row < 1) return null
        result += Cell(col - 1, row - 1)
    }
    return result
}

private fun formatRouteCells(points: List<Cell>): String =
    points.joinToString("; ") { "${it.col + 1},${it.row + 1}" }

private fun Tool.blockType(): BlockType? = when (this) {
    Tool.Floor -> BlockType.Floor
    Tool.Path -> BlockType.Path
    Tool.Wall -> BlockType.Wall
    Tool.Obstacle -> BlockType.Obstacle
    Tool.Platform -> BlockType.Platform
    Tool.Trap -> BlockType.Trap
    Tool.Hazard -> BlockType.Hazard
    Tool.SafeZone -> BlockType.SafeZone
    Tool.Key -> BlockType.Key
    Tool.Door -> BlockType.Door
    Tool.Teleporter -> BlockType.Teleporter
    Tool.Crate -> BlockType.Crate
    Tool.MovingObstacle -> BlockType.MovingObstacle
    Tool.Enemy -> BlockType.Enemy
    else -> null
}

private fun Tool.catalogEntityType(): String? = when (this) {
    Tool.Floor -> "floor"
    Tool.Path -> "path"
    Tool.Wall -> "wall"
    Tool.Obstacle -> "obstacle"
    Tool.Platform -> "platform"
    Tool.Trap -> "trap"
    Tool.Hazard -> "damage_zone"
    Tool.SafeZone -> "safe_zone"
    Tool.Key -> "key"
    Tool.Door -> "door"
    Tool.Teleporter -> "teleporter"
    Tool.Crate -> "crate"
    Tool.MovingObstacle -> "moving_obstacle"
    Tool.Enemy -> "enemy"
    else -> null
}

private fun toolForCatalogElement(entityType: String): Tool? = when (entityType) {
    "floor" -> Tool.Floor
    "path" -> Tool.Path
    "wall" -> Tool.Wall
    "obstacle" -> Tool.Obstacle
    "platform" -> Tool.Platform
    "trap" -> Tool.Trap
    "damage_zone" -> Tool.Hazard
    "safe_zone" -> Tool.SafeZone
    "key" -> Tool.Key
    "door" -> Tool.Door
    "teleporter" -> Tool.Teleporter
    "crate" -> Tool.Crate
    "moving_obstacle" -> Tool.MovingObstacle
    "enemy" -> Tool.Enemy
    else -> null
}

private fun Tool.previewColor(catalog: List<ElementDefinitionInfo>): Color {
    val catalogColor = catalogEntityType()?.let { type ->
        catalog.firstOrNull { it.entityType == type }?.previewColor
    }
    return parseEditorColor(catalogColor, previewColor())
}

private fun Tool.previewGlyph(catalog: List<ElementDefinitionInfo>): String {
    val catalogShape = catalogEntityType()?.let { type ->
        catalog.firstOrNull { it.entityType == type }?.shape
    }
    return when (catalogShape) {
        "circle" -> "●"
        "line" -> "━"
        "rect", "rectangle" -> "■"
        else -> previewGlyph()
    }
}

@Composable
private fun CanvasToolPalette(
    selectedTool: Tool,
    catalog: List<ElementDefinitionInfo>,
    modifier: Modifier = Modifier,
    onSelect: (Tool) -> Unit,
) {
    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(16.dp),
        color = MaterialTheme.colorScheme.surface.copy(alpha = 0.96f),
        tonalElevation = 4.dp,
        shadowElevation = 5.dp,
    ) {
        LazyRow(
            contentPadding = PaddingValues(horizontal = 8.dp, vertical = 6.dp),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            items(Tool.values().filter { it != Tool.Route && it != Tool.Sensor }, key = { it.name }) { item ->
                FilterChip(
                    selected = selectedTool == item,
                    onClick = { onSelect(item) },
                    modifier = Modifier.semantics {
                        contentDescription = "Selecionar ferramenta: ${item.label}"
                    },
                    label = {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(5.dp),
                        ) {
                            Text(
                                item.previewGlyph(catalog),
                                color = item.previewColor(catalog),
                                style = MaterialTheme.typography.titleSmall,
                                fontWeight = FontWeight.Bold,
                            )
                            Text(item.label, maxLines = 1)
                        }
                    },
                )
            }
        }
    }
}


@Composable
fun PhaseEditorScreen(
    draft: EditorDraft, canUndo: Boolean, canRedo: Boolean, saving: Boolean,
    catalog: List<ElementDefinitionInfo>, catalogLoading: Boolean,
    prefabs: List<PrefabSummary>, prefabsLoading: Boolean,
    pendingPrefabBlocks: List<GridBlock>?,
    testing: Boolean, onStartTest: () -> Unit,
    onRefreshPrefabs: () -> Unit,
    onSavePrefab: (String, Set<Int>) -> Unit,
    onInsertPrefab: (String) -> Unit,
    onPrefabPlaced: () -> Unit,
    onDeletePrefab: (String) -> Unit,
    onEdit: ((EditorDraft) -> EditResult) -> String?, onNotify: (String) -> Unit,
    onUndo: () -> Unit, onRedo: () -> Unit, onSave: () -> Unit, onExit: () -> Unit,
) {
    // Fluxo guiado: começa colocando A, depois B, depois blocos.
    var tool by rememberSaveable(draft.phaseId) {
        mutableStateOf(if (draft.phaseId != null) Tool.Select else Tool.Start)
    }
    var selectedBlockIndices by rememberSaveable(draft.phaseId) { mutableStateOf(emptyList<Int>()) }
    var selectedPoint by rememberSaveable(draft.phaseId) { mutableStateOf<SelectedPoint?>(null) }
    var routeEditIndex by rememberSaveable(draft.phaseId) { mutableStateOf<Int?>(null) }
    var routeEditPoints by remember { mutableStateOf(emptyList<Cell>()) }
    var sensorEditIndex by rememberSaveable(draft.phaseId) { mutableStateOf<Int?>(null) }
    var sensorEditMode by rememberSaveable(draft.phaseId) { mutableStateOf(SensorEditMode.Range) }
    var cellSelection by remember { mutableStateOf(GridCellSelection()) }
    var selectedBlockType by rememberSaveable { mutableStateOf(BlockType.Wall) }
    var clipboard by remember { mutableStateOf(emptyList<GridBlock>()) }
    var pasteCount by remember { mutableStateOf(0) }
    var widthText by rememberSaveable { mutableStateOf("1") }
    var heightText by rememberSaveable { mutableStateOf("1") }
    var rotationText by rememberSaveable { mutableStateOf("0") }
    var offsetXText by rememberSaveable { mutableStateOf("0") }
    var offsetYText by rememberSaveable { mutableStateOf("0") }
    var keyIdText by rememberSaveable { mutableStateOf("main-key") }
    var cooldownText by rememberSaveable { mutableStateOf("1") }
    var impulseText by rememberSaveable { mutableStateOf("5") }
    var teleporterPairIdText by rememberSaveable { mutableStateOf("") }
    var routeText by rememberSaveable { mutableStateOf("") }
    var speedText by rememberSaveable { mutableStateOf("1") }
    var loopEnabled by rememberSaveable { mutableStateOf(false) }
    var radiusText by rememberSaveable { mutableStateOf("0.5") }
    var damageText by rememberSaveable { mutableStateOf("1") }
    var triggerModeText by rememberSaveable { mutableStateOf("contact") }
    var triggerRangeText by rememberSaveable { mutableStateOf("1") }
    var delaySecondsText by rememberSaveable { mutableStateOf("1") }
    var behaviorText by rememberSaveable { mutableStateOf("patrol") }
    var targetEntityIdText by rememberSaveable { mutableStateOf("") }
    var guardTargetIdText by rememberSaveable { mutableStateOf("") }
    var detectionRangeText by rememberSaveable { mutableStateOf("5") }
    var fovDegreesText by rememberSaveable { mutableStateOf("360") }
    var guardRadiusText by rememberSaveable { mutableStateOf("2") }
    var objectiveText by rememberSaveable { mutableStateOf("protect") }
    var thicknessText by rememberSaveable { mutableStateOf("0.25") }
    var colorText by rememberSaveable { mutableStateOf("#39434f") }
    var confirmExit by rememberSaveable { mutableStateOf(false) }
    var showLayerDialog by rememberSaveable { mutableStateOf(false) }
    var layerToDeleteId by rememberSaveable { mutableStateOf<String?>(null) }
    var expandedGroupIds by remember { mutableStateOf(emptySet<String>()) }
    var showElementCatalog by rememberSaveable { mutableStateOf(false) }
    var showHelp by rememberSaveable { mutableStateOf(false) }
    var showPrefabLibrary by rememberSaveable { mutableStateOf(false) }
    var showSavePrefabDialog by rememberSaveable { mutableStateOf(false) }
    var prefabToDeleteId by rememberSaveable { mutableStateOf<String?>(null) }
    var prefabNameText by rememberSaveable { mutableStateOf("") }
    var showRuleEditor by rememberSaveable(draft.phaseId) { mutableStateOf(false) }
    var ruleEditorBlockIndex by rememberSaveable(draft.phaseId) { mutableStateOf<Int?>(null) }
    var ruleEditIndex by rememberSaveable(draft.phaseId) { mutableStateOf<Int?>(null) }
    var ruleConditionType by rememberSaveable { mutableStateOf("proximity") }
    var ruleConditionTarget by rememberSaveable { mutableStateOf("\$agent") }
    var ruleConditionRadius by rememberSaveable { mutableStateOf("2.0") }
    var ruleConditionItem by rememberSaveable { mutableStateOf("main-key") }
    var ruleConditionEvent by rememberSaveable { mutableStateOf("entity.activated") }
    var ruleConditionSource by rememberSaveable { mutableStateOf("") }
    var ruleActionType by rememberSaveable { mutableStateOf("emit_event") }
    var ruleActionTarget by rememberSaveable { mutableStateOf("") }
    var ruleActionEvent by rememberSaveable { mutableStateOf("entity.activated") }
    var ruleActionPayloadJson by rememberSaveable { mutableStateOf("{}") }
    var ruleActionState by rememberSaveable { mutableStateOf("active") }
    var ruleActionFlag by rememberSaveable { mutableStateOf(true) }
    var ruleActionImpulse by rememberSaveable { mutableStateOf("1.0") }
    var ruleOnce by rememberSaveable { mutableStateOf(true) }
    var ruleAdditionalActions by remember { mutableStateOf(emptyList<EditorRuleAction>()) }
    var newLayerName by rememberSaveable { mutableStateOf("") }
    var zoomCommand by remember { mutableStateOf<ZoomCommand?>(null) }
    var showIssues by rememberSaveable(draft.phaseId) { mutableStateOf(false) }
    val issues = draft.readinessIssues()
    val gridHeight = (LocalConfiguration.current.screenHeightDp * 0.34f).coerceIn(200f, 380f).dp
    val loadBlockFields: (GridBlock) -> Unit = { block ->
        selectedBlockType = block.type
        widthText = block.w.toString()
        heightText = block.h.toString()
        rotationText = block.rotationDegrees.toString()
        offsetXText = block.offsetX.toString()
        offsetYText = block.offsetY.toString()
        keyIdText = block.keyId
        cooldownText = block.cooldownSteps.toString()
        impulseText = block.maximumImpulse.toString()
        teleporterPairIdText = block.teleporterPairId
        routeText = formatRouteCells(block.route)
        speedText = block.speed.toString()
        loopEnabled = block.loop
        radiusText = block.radius.toString()
        damageText = block.damage.toString()
        triggerModeText = block.triggerMode
        triggerRangeText = block.triggerRange.toString()
        delaySecondsText = block.delaySeconds.toString()
        behaviorText = block.behavior
        targetEntityIdText = block.targetEntityId
        guardTargetIdText = block.guardTargetId
        detectionRangeText = block.detectionRange.toString()
        fovDegreesText = block.fovDegrees.toString()
        guardRadiusText = block.guardRadius.toString()
        objectiveText = block.objective
        thicknessText = block.thickness.toString()
        colorText = block.colorOverride ?: if (block.type == BlockType.Path) "#596675" else "#39434f"
    }
    val beginRuleEdit: (Int, Int?) -> Unit = { blockIndex, ruleIndex ->
        val existing = ruleIndex?.let { draft.blocks.getOrNull(blockIndex)?.rules?.getOrNull(it) }
        ruleEditorBlockIndex = blockIndex
        ruleEditIndex = ruleIndex
        if (existing == null) {
            ruleConditionType = "proximity"
            ruleConditionTarget = "\$agent"
            ruleConditionRadius = "2.0"
            ruleConditionItem = "main-key"
            ruleConditionEvent = "entity.activated"
            ruleConditionSource = ""
            ruleActionType = "emit_event"
            ruleActionTarget = ""
            ruleActionEvent = "entity.activated"
            ruleActionPayloadJson = "{}"
            ruleActionState = "active"
            ruleActionFlag = true
            ruleActionImpulse = "1.0"
            ruleOnce = true
            ruleAdditionalActions = emptyList()
        } else {
            val condition = existing.condition
            ruleConditionType = condition.type
            ruleConditionTarget = condition.targetEntityId ?: "\$agent"
            ruleConditionRadius = (condition.radius ?: 2.0).toString()
            ruleConditionItem = condition.itemId ?: "main-key"
            ruleConditionEvent = condition.eventName ?: "entity.activated"
            ruleConditionSource = condition.sourceEntityId ?: ""
            val action = existing.actions.first()
            ruleActionType = action.type
            ruleActionTarget = action.targetEntityId ?: ""
            ruleActionEvent = action.eventName ?: "entity.activated"
            ruleActionPayloadJson = action.payloadJson ?: "{}"
            ruleActionState = action.state ?: "active"
            ruleActionFlag = action.isOpen ?: action.enabled ?: true
            ruleActionImpulse = (action.impulse ?: 1.0).toString()
            ruleOnce = existing.once
            ruleAdditionalActions = existing.actions.drop(1)
        }
        showRuleEditor = true
    }
    val hierarchyRows = buildList {
        val emittedGroups = mutableSetOf<String>()
        draft.blocks.forEachIndexed { index, block ->
            val groupId = block.groupId
            if (groupId == null) {
                add(HierarchyRow(key = "block-$index", blockIndex = index))
            } else if (emittedGroups.add(groupId)) {
                val members = draft.blocks.indices.filter { draft.blocks[it].groupId == groupId }
                add(HierarchyRow(key = "group-$groupId", groupId = groupId, members = members))
                if (groupId in expandedGroupIds) {
                    members.forEach { memberIndex ->
                        add(HierarchyRow(key = "member-$memberIndex", groupId = groupId, blockIndex = memberIndex))
                    }
                }
            }
        }
    }
    val dirty = draft.start != null || draft.goal != null || draft.blocks.isNotEmpty()
    LaunchedEffect(draft.layers, draft.blocks) {
        selectedBlockIndices = selectedBlockIndices.filter { index ->
            draft.blocks.getOrNull(index)?.let { draft.isVisible(it) && !draft.isLocked(it) } == true
        }
        if (draft.layers.firstOrNull { it.id == "default" }?.let { it.visible && !it.locked } != true) {
            selectedPoint = null
        }
        if (routeEditIndex != null && routeEditIndex !in draft.blocks.indices) {
            routeEditIndex = null
            routeEditPoints = emptyList()
            tool = Tool.Select
        }
        if (sensorEditIndex != null && sensorEditIndex !in draft.blocks.indices) {
            sensorEditIndex = null
            tool = Tool.Select
        }
    }
    fun requestExit() {
        if (dirty) confirmExit = true else onExit()
    }
    BackHandler(onBack = { requestExit() })

    fun report(error: String?) { if (error != null) onNotify(error) }

    val tapCell: (Cell) -> Unit = { cell ->
        val blockType = tool.blockType()
        if (pendingPrefabBlocks != null) {
            val firstNewIndex = draft.blocks.size
            val error = onEdit { it.insertPrefab(pendingPrefabBlocks, cell) }
            report(error)
            if (error == null) {
                selectedBlockIndices = (firstNewIndex until firstNewIndex + pendingPrefabBlocks.size).toList()
                selectedPoint = null
                tool = Tool.Select
                onPrefabPlaced()
            }
        } else if (tool == Tool.Route) {
            val index = routeEditIndex
            if (index == null || index !in draft.blocks.indices) {
                onNotify("Selecione um obstáculo móvel ou inimigo e inicie a edição visual da rota.")
            } else if (!draft.contains(cell)) {
                onNotify("O ponto da rota precisa ficar dentro da grade.")
            } else if (routeEditPoints.lastOrNull() != cell) {
                routeEditPoints = routeEditPoints + cell
            }
        } else when {
            tool == Tool.SelectCells -> {
                val next = cellSelection.toggle(draft, cell)
                if (next == null) onNotify("Célula fora da grade ou limite de seleção atingido.")
                else cellSelection = next
            }
            tool == Tool.Select -> {
                val hit = draft.blocks.indexOfLast {
                    it.covers(cell) && draft.isVisible(it) && !draft.isLocked(it)
                }
                if (hit >= 0) {
                    selectedPoint = null
                    val hitBlock = draft.blocks[hit]
                    val groupIndices = hitBlock.groupId?.let { groupId ->
                        draft.blocks.indices.filter { index ->
                            draft.blocks[index].groupId == groupId &&
                                draft.isVisible(draft.blocks[index]) &&
                                !draft.isLocked(draft.blocks[index])
                        }
                    } ?: listOf(hit)
                    val selectedSet = selectedBlockIndices.toSet()
                    val groupSet = groupIndices.toSet()
                    val nextSelection = if (groupSet.all { it in selectedSet }) {
                        selectedBlockIndices.filterNot { it in groupSet }
                    } else {
                        (selectedBlockIndices + groupIndices).distinct()
                    }
                    selectedBlockIndices = nextSelection
                    nextSelection.singleOrNull()?.let { index ->
                        val selected = draft.blocks[index]
                        selectedBlockType = selected.type
                        widthText = selected.w.toString()
                        heightText = selected.h.toString()
                        offsetXText = selected.offsetX.toString()
                        offsetYText = selected.offsetY.toString()
                        keyIdText = selected.keyId
                        cooldownText = selected.cooldownSteps.toString()
                        impulseText = selected.maximumImpulse.toString()
                        teleporterPairIdText = selected.teleporterPairId
                        routeText = formatRouteCells(selected.route)
                        speedText = selected.speed.toString()
                        loopEnabled = selected.loop
                        radiusText = selected.radius.toString()
                        damageText = selected.damage.toString()
                        triggerModeText = selected.triggerMode
                        triggerRangeText = selected.triggerRange.toString()
                        delaySecondsText = selected.delaySeconds.toString()
                        behaviorText = selected.behavior
                        targetEntityIdText = selected.targetEntityId
                        guardTargetIdText = selected.guardTargetId
                        detectionRangeText = selected.detectionRange.toString()
                        fovDegreesText = selected.fovDegrees.toString()
                        guardRadiusText = selected.guardRadius.toString()
                        objectiveText = selected.objective
                        thicknessText = selected.thickness.toString()
                        colorText = selected.colorOverride ?: if (selected.type == BlockType.Path) "#596675" else "#39434f"
                    }
                } else {
                    selectedBlockIndices = emptyList()
                    val principalEditable =
                        draft.layers.firstOrNull { it.id == "default" }?.let { it.visible && !it.locked } == true
                    val point = when {
                        !principalEditable -> null
                        draft.start == cell -> SelectedPoint.Start
                        draft.goal == cell -> SelectedPoint.Goal
                        else -> null
                    }
                    selectedPoint = if (point == selectedPoint) null else point
                    if (point == null) onNotify("Nenhum objeto editável nesse quadrado.")
                }
            }
            tool == Tool.Start -> {
                val error = onEdit { it.setPoint(true, cell) }
                report(error)
                if (error == null && draft.goal == null) tool = Tool.Goal
            }
            tool == Tool.Goal -> {
                val error = onEdit { it.setPoint(false, cell) }
                report(error)
                if (error == null) tool = Tool.Wall
            }
            blockType == BlockType.Path -> {
                val thickness = thicknessText.replace(',', '.').toDoubleOrNull() ?: 0.25
                report(onEdit { it.addPathSegment(cell, cell, thickness) })
            }
            blockType != null -> {
                val w = widthText.toIntOrNull()?.coerceAtLeast(1) ?: 1
                val h = heightText.toIntOrNull()?.coerceAtLeast(1) ?: 1
                report(onEdit { it.addSized(blockType, cell, w, h) })
            }
            tool == Tool.Erase -> onEdit { EditResult(it.erase(cell)) }
        }
    }
    val dragRect: (Cell, Cell) -> Unit = { from, to ->
        when (val blockType = tool.blockType()) {
            null -> when (tool) {
                Tool.Start, Tool.Goal -> tapCell(to)
                Tool.SelectCells -> {
                    val next = cellSelection.rectangle(draft, from, to)
                    if (next == null) onNotify("A seleção excede o limite de " + GridCellSelection.MAX_CELLS + " células.")
                    else cellSelection = next
                }
                Tool.Select -> {
                    val point = selectedPoint
                    if (point != null) {
                        val origin = if (point == SelectedPoint.Start) draft.start else draft.goal
                        if (origin == from) {
                            report(onEdit { it.setPoint(point == SelectedPoint.Start, to) })
                        }
                    } else {
                        val hit = draft.blocks.indexOfLast {
                            it.covers(from) && draft.isVisible(it) && !draft.isLocked(it)
                        }
                        val selected = selectedBlockIndices.filter { it in draft.blocks.indices }
                        if (hit in selected && selected.isNotEmpty()) {
                            report(onEdit { it.moveBlocks(selected.toSet(), to.col - from.col, to.row - from.row) })
                        }
                    }
                }
                else -> Unit
            }
            else -> report(onEdit {
                if (blockType == BlockType.Path) {
                    val thickness = thicknessText.replace(',', '.').toDoubleOrNull() ?: 0.25
                    it.addPathSegment(from, to, thickness)
                } else it.addBlock(blockType, from, to)
            })
        }
    }
    val eraseCell: (Cell) -> Unit = { cell -> onEdit { EditResult(it.erase(cell)) } }

    Column(
        Modifier
            .fillMaxSize()
            .padding(horizontal = 12.dp, vertical = 8.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
            TextButton(onClick = { requestExit() }) { Text("← Sair") }
            Column(Modifier.weight(1f).padding(horizontal = 8.dp)) {
                Text(draft.name, style = MaterialTheme.typography.titleMedium, maxLines = 1)
                Text("${draft.cols} × ${draft.rows}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            Button(
                onClick = { if (issues.isEmpty()) onSave() else showIssues = true },
                enabled = !saving && !testing,
            ) {
                Text(if (saving) "Salvando…" else "Salvar")
            }
        }
        LazyRow(
            Modifier.fillMaxWidth(),
            contentPadding = PaddingValues(horizontal = 2.dp),
            horizontalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            item {
                TextButton(onClick = { showElementCatalog = true }) {
                    Text("Biblioteca${if (catalogLoading) "…" else " (${catalog.size})"}")
                }
            }
            item {
                TextButton(onClick = {
                    onRefreshPrefabs()
                    showPrefabLibrary = true
                }) { Text("Modelos (${prefabs.size})") }
            }
            item {
                OutlinedButton(
                    onClick = { if (issues.isEmpty()) onStartTest() else showIssues = true },
                    enabled = !saving && !testing,
                ) {
                    Text(if (testing) "Preparando…" else "Testar fase")
                }
            }
            item {
                TextButton(onClick = { showHelp = true }) { Text("Ajuda") }
            }
        }
        if (saving) LinearProgressIndicator(Modifier.fillMaxWidth())
        if (pendingPrefabBlocks != null) {
            Text(
                "Modelo pronto: toque na grade para escolher o ponto de inserção.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.primary,
            )
        }
        if (routeEditIndex != null) {
            Text(
                "Rota: ${routeEditPoints.size} ponto(s). Toque na grade para adicionar.",
                style = MaterialTheme.typography.labelLarge,
            )
            Row(
                Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(6.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                TextButton(onClick = {
                    if (routeEditPoints.isNotEmpty()) routeEditPoints = routeEditPoints.dropLast(1)
                }, enabled = routeEditPoints.isNotEmpty()) { Text("Desfazer ponto") }
                TextButton(onClick = { routeEditPoints = emptyList() }, enabled = routeEditPoints.isNotEmpty()) {
                    Text("Limpar pontos")
                }
                TextButton(onClick = {
                    routeEditIndex = null
                    routeEditPoints = emptyList()
                    tool = Tool.Select
                }) { Text("Cancelar") }
                Button(onClick = {
                    val index = routeEditIndex
                    if (index != null) {
                        val block = draft.blocks.getOrNull(index)
                        if (block != null) {
                            val error = onEdit {
                                it.updateBlock(index, block.type, block.w, block.h, route = routeEditPoints)
                            }
                            report(error)
                            if (error == null) {
                                routeEditIndex = null
                                routeEditPoints = emptyList()
                                tool = Tool.Select
                            }
                        }
                    }
                }, enabled = routeEditPoints.distinct().size >= 2) { Text("Aplicar rota") }
            }
        }
        if (sensorEditIndex != null) {
            Row(
                Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(5.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text("Sensor", style = MaterialTheme.typography.labelLarge)
                FilterChip(
                    selected = sensorEditMode == SensorEditMode.Range,
                    onClick = { sensorEditMode = SensorEditMode.Range },
                    label = { Text("Raio") },
                )
                FilterChip(
                    selected = sensorEditMode == SensorEditMode.FieldOfView,
                    onClick = { sensorEditMode = SensorEditMode.FieldOfView },
                    label = { Text("Campo de visão") },
                )
                TextButton(onClick = {
                    sensorEditIndex = null
                    tool = Tool.Select
                }) { Text("Cancelar") }
                Button(onClick = {
                    val index = sensorEditIndex
                    val block = index?.let { draft.blocks.getOrNull(it) }
                    val range = detectionRangeText.replace(',', '.').toDoubleOrNull()
                    val fov = fovDegreesText.replace(',', '.').toDoubleOrNull()
                    if (index != null && block != null && range != null && fov != null) {
                        val error = onEdit {
                            it.updateBlock(
                                index, block.type, block.w, block.h,
                                detectionRange = range, fovDegrees = fov,
                            )
                        }
                        report(error)
                        if (error == null) {
                            sensorEditIndex = null
                            tool = Tool.Select
                        }
                    } else onNotify("Informe raio e campo de visão válidos.")
                }) { Text("Aplicar sensor") }
            }
        }
        Text(
            when {
                draft.start == null -> "1) Toque no quadrado de partida (A)."
                draft.goal == null -> "2) Toque no quadrado de chegada (B)."
                issues.isNotEmpty() -> "⚠ ${issues.size} pendência(s) impedem salvar. Toque em Salvar para ver e corrigir."
                else -> "3) Coloque paredes e obstáculos para forçar o desvio. Salve quando terminar."
            },
            style = MaterialTheme.typography.bodySmall,
            color = if (issues.isNotEmpty() && draft.start != null && draft.goal != null)
                MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Box(Modifier.fillMaxWidth().height(gridHeight)) {
            GridCanvas(
                draft = draft, move = tool == Tool.Move, tool = tool,
                pathThickness = thicknessText.replace(',', '.').toDoubleOrNull() ?: 0.25,
                selectedBlockIndices = selectedBlockIndices, selectedPoint = selectedPoint,
                selectedCells = cellSelection.cells,
                routePreviewIndex = routeEditIndex, routePreview = routeEditPoints,
                sensorPreviewIndex = sensorEditIndex,
                sensorPreviewRange = detectionRangeText.replace(',', '.').toDoubleOrNull() ?: 0.0,
                sensorPreviewFov = fovDegreesText.replace(',', '.').toDoubleOrNull() ?: 360.0,
                zoomCommand = zoomCommand,
                onZoomHandled = { zoomCommand = null }, onTap = tapCell, onDragRect = dragRect,
                onDragContinuous = { from, to, dx, dy ->
                    if (tool == Tool.Select) {
                        val point = selectedPoint
                        if (point != null) {
                            report(onEdit { it.setPoint(point == SelectedPoint.Start, to) })
                        } else {
                            val hit = draft.blocks.indexOfLast {
                                it.covers(from) && draft.isVisible(it) && !draft.isLocked(it)
                            }
                            val selected = selectedBlockIndices.filter { it in draft.blocks.indices }
                            if (hit in selected && selected.isNotEmpty()) {
                                report(onEdit { it.moveBlocksByOffset(selected.toSet(), dx, dy) })
                            }
                        }
                    } else if (tool == Tool.Sensor) {
                        val index = sensorEditIndex
                        val block = index?.let { draft.blocks.getOrNull(it) }
                        if (block != null) {
                            val centerX = block.col + block.footprintWidth / 2.0 + block.offsetX
                            val centerY = block.row + block.footprintHeight / 2.0 + block.offsetY
                            val targetX = to.col + 0.5
                            val targetY = to.row + 0.5
                            if (sensorEditMode == SensorEditMode.Range) {
                                val dx = targetX - centerX
                                val dy = targetY - centerY
                                detectionRangeText = kotlin.math.sqrt(dx * dx + dy * dy)
                                    .coerceAtLeast(0.5).toString()
                            } else {
                                val angle = Math.toDegrees(kotlin.math.atan2(targetY - centerY, targetX - centerX))
                                val difference = ((angle - block.rotationDegrees + 540.0) % 360.0) - 180.0
                                fovDegreesText = (kotlin.math.abs(difference) * 2.0)
                                    .coerceIn(1.0, 360.0).toString()
                            }
                        }
                    }
                },
                onEraseCell = eraseCell,
            )
        }
        CanvasToolPalette(
            selectedTool = tool,
            catalog = catalog,
            modifier = Modifier.fillMaxWidth(),
            onSelect = { item ->
                tool = item
                if (item != Tool.SelectCells) cellSelection = GridCellSelection()
                if (item != Tool.Select) selectedPoint = null
                routeEditIndex = null
                routeEditPoints = emptyList()
                sensorEditIndex = null
            },
        )
        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(
                "A: ${draft.start?.let { "(${it.col + 1}, ${it.row + 1})" } ?: "—"} · B: ${draft.goal?.let { "(${it.col + 1}, ${it.row + 1})" } ?: "—"} · ${draft.blocks.size} blocos",
                style = MaterialTheme.typography.labelSmall,
            )
            LazyRow(horizontalArrangement = Arrangement.spacedBy(2.dp)) {
                item { TextButton(onClick = onUndo, enabled = canUndo) { Text("Desfazer") } }
                item { TextButton(onClick = onRedo, enabled = canRedo) { Text("Refazer") } }
                item { TextButton(onClick = { zoomCommand = ZoomCommand.Out }) { Text("Zoom −") } }
                item { TextButton(onClick = { zoomCommand = ZoomCommand.In }) { Text("Zoom +") } }
                item { TextButton(onClick = { zoomCommand = ZoomCommand.Fit }) { Text("Ajustar") } }
            }
        }
        Column(
            Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
        val selectedIndices = selectedBlockIndices.filter { it in draft.blocks.indices }
        if (tool == Tool.Enemy) {
            val enemyColor = Color(0xFFB84C54)
            Surface(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(14.dp),
                color = enemyColor.copy(alpha = 0.12f),
                border = BorderStroke(1.5.dp, enemyColor),
            ) {
                Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("● Inimigo", style = MaterialTheme.typography.titleMedium, color = enemyColor, fontWeight = FontWeight.Bold)
                    Text(
                        "Toque na grade para colocar. Depois toque em “Editar inimigo” para definir comportamento e rota.",
                        style = MaterialTheme.typography.bodySmall,
                    )
                    val lastEnemy = draft.blocks.indexOfLast { it.type == BlockType.Enemy }
                    Button(
                        enabled = lastEnemy >= 0,
                        onClick = {
                            val enemy = draft.blocks[lastEnemy]
                            loadBlockFields(enemy)
                            tool = Tool.Select
                            selectedPoint = null
                            selectedBlockIndices = listOf(lastEnemy)
                        },
                    ) { Text("Editar inimigo", maxLines = 1, softWrap = false) }
                }
            }
        }
        if (tool == Tool.SelectCells) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Text(
                    "Células selecionadas: " + cellSelection.cells.size,
                    style = MaterialTheme.typography.labelSmall,
                    modifier = Modifier.weight(1f),
                )
                TextButton(onClick = { cellSelection = GridCellSelection() }, enabled = cellSelection.cells.isNotEmpty()) {
                    Text("Limpar seleção")
                }
            }
        }
        val pointSelection = selectedPoint
        if (tool == Tool.Select && (pointSelection != null || selectedIndices.isNotEmpty() || clipboard.isNotEmpty())) {
            if (pointSelection != null) {
                val pointCell = if (pointSelection == SelectedPoint.Start) draft.start else draft.goal
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text("Selecionado: ${pointSelection.label} · arraste para mover", style = MaterialTheme.typography.labelSmall, modifier = Modifier.weight(1f))
                    TextButton(onClick = {
                        if (pointCell != null) report(onEdit { EditResult(it.erase(pointCell)) })
                        selectedPoint = null
                    }, enabled = pointCell != null) { Text("Excluir") }
                }
            } else {
                val selected = draft.blocks.getOrNull(selectedIndices.singleOrNull() ?: -1)
                Text(
                    if (selected == null) "Selecionados: ${selectedIndices.size} blocos"
                    else "Selecionado: ${selected.type.label} · ${selected.footprintWidth}×${selected.footprintHeight} · ${selected.rotationDegrees}°",
                    style = MaterialTheme.typography.labelMedium,
                )
                Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(4.dp), verticalAlignment = Alignment.CenterVertically) {
                    if (selected != null && !selected.type.circular) {
                        TextButton(onClick = {
                            val nextAngle = (selected.rotationDegrees + 90.0) % 360.0
                            val error = onEdit { it.rotateBlock(selectedIndices.single()) }
                            report(error)
                            if (error == null) rotationText = nextAngle.toString()
                        }) { Text("Girar 90°") }
                    }
                    if (selectedIndices.isNotEmpty()) {
                        TextButton(onClick = {
                            clipboard = selectedIndices.map { draft.blocks[it] }
                            pasteCount = 0
                            onNotify("${clipboard.size} bloco(s) copiado(s).")
                        }) { Text("Copiar") }
                        TextButton(onClick = {
                            val firstNewIndex = draft.blocks.size
                            val delta = pasteCount + 1
                            val error = onEdit { it.pasteBlocks(clipboard, delta, delta) }
                            report(error)
                            if (error == null) {
                                selectedBlockIndices = (firstNewIndex until firstNewIndex + clipboard.size).toList()
                                pasteCount += 1
                            }
                        }, enabled = clipboard.isNotEmpty()) { Text("Colar") }
                        TextButton(onClick = {
                            val firstNewIndex = draft.blocks.size
                            val error = onEdit { it.duplicateBlocks(selectedIndices.toSet()) }
                            report(error)
                            if (error == null) selectedBlockIndices = (firstNewIndex until firstNewIndex + selectedIndices.size).toList()
                        }) { Text("Duplicar") }
                        TextButton(onClick = {
                            report(onEdit { it.removeBlocks(selectedIndices.toSet()) })
                            selectedBlockIndices = emptyList()
                        }) { Text("Excluir") }
                    } else {
                        TextButton(onClick = {
                            val firstNewIndex = draft.blocks.size
                            val delta = pasteCount + 1
                            val error = onEdit { it.pasteBlocks(clipboard, delta, delta) }
                            report(error)
                            if (error == null) {
                                selectedBlockIndices = (firstNewIndex until firstNewIndex + clipboard.size).toList()
                                pasteCount += 1
                            }
                        }, enabled = clipboard.isNotEmpty()) { Text("Colar") }
                    }
                }
            }
        }
        if (tool == Tool.Select && selectedIndices.size >= 2) {
            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text("Alinhamento", style = MaterialTheme.typography.labelLarge)
                LazyRow(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    items(listOf(
                        "left" to "Esquerda",
                        "center_x" to "Centro X",
                        "right" to "Direita",
                        "top" to "Topo",
                        "center_y" to "Centro Y",
                        "bottom" to "Base",
                    )) { (alignment, label) ->
                        TextButton(onClick = {
                            report(onEdit { it.alignBlocks(selectedIndices.toSet(), alignment) })
                        }) { Text(label) }
                    }
                }
                if (selectedIndices.size >= 3) {
                    Text("Distribuição", style = MaterialTheme.typography.labelLarge)
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                        item {
                            TextButton(onClick = {
                                report(onEdit { it.distributeBlocks(selectedIndices.toSet(), "horizontal") })
                            }) { Text("Distribuir horizontal") }
                        }
                        item {
                            TextButton(onClick = {
                                report(onEdit { it.distributeBlocks(selectedIndices.toSet(), "vertical") })
                            }) { Text("Distribuir vertical") }
                        }
                    }
                }
            }
        }
        if (tool == Tool.Select && (
                selectedIndices.size >= 2 ||
                    selectedIndices.any { draft.blocks[it].groupId != null }
            )) {
            LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                if (selectedIndices.size >= 2) {
                    item {
                        TextButton(onClick = {
                            prefabNameText = ""
                            showSavePrefabDialog = true
                        }) { Text("Salvar como modelo") }
                    }
                    item {
                        TextButton(onClick = {
                            report(onEdit { it.groupBlocks(selectedIndices.toSet()) })
                        }) { Text("Agrupar") }
                    }
                    item {
                        TextButton(onClick = {
                            report(onEdit { it.rotateBlocks(selectedIndices.toSet()) })
                        }) { Text("Girar grupo 90°") }
                    }
                }
                if (selectedIndices.any { draft.blocks[it].groupId != null }) {
                    item {
                        TextButton(onClick = {
                            report(onEdit { it.ungroupBlocks(selectedIndices.toSet()) })
                        }) { Text("Desagrupar") }
                    }
                }
                val oneSelected = draft.blocks.getOrNull(selectedIndices.singleOrNull() ?: -1)
                if (oneSelected?.groupId != null) {
                    item {
                        TextButton(onClick = {
                            selectedBlockIndices = draft.blocks.indices.filter { index ->
                                draft.blocks[index].groupId == oneSelected.groupId &&
                                    draft.isVisible(draft.blocks[index]) &&
                                    !draft.isLocked(draft.blocks[index])
                            }
                        }) { Text("Selecionar grupo") }
                    }
                }
            }
        }
        if (tool == Tool.Select && selectedIndices.size == 1) {
            val index = selectedIndices.single()
            val selected = draft.blocks[index]
            val applyProperties: () -> Unit = {
                        val width = widthText.toIntOrNull() ?: selected.w
                        val height = heightText.toIntOrNull() ?: selected.h
                        val angle = rotationText.replace(',', '.').toDoubleOrNull() ?: selected.rotationDegrees
                        val offsetX = offsetXText.replace(',', '.').toDoubleOrNull() ?: selected.offsetX
                        val offsetY = offsetYText.replace(',', '.').toDoubleOrNull() ?: selected.offsetY
                        val cooldown = cooldownText.toIntOrNull() ?: selected.cooldownSteps
                        val impulse = impulseText.replace(',', '.').toDoubleOrNull() ?: selected.maximumImpulse
                        val route = if (selectedBlockType == BlockType.MovingObstacle || selectedBlockType == BlockType.Enemy) parseRouteCells(routeText) else null
                        if ((selectedBlockType == BlockType.MovingObstacle || selectedBlockType == BlockType.Enemy) && route == null) {
                            onNotify("Rota inválida. Use coluna,linha; coluna,linha (coordenadas a partir de 1).")
                        } else {
                            val speed = speedText.replace(',', '.').toDoubleOrNull() ?: selected.speed
                            val radius = radiusText.replace(',', '.').toDoubleOrNull() ?: selected.radius
                            val damage = damageText.replace(',', '.').toDoubleOrNull() ?: selected.damage
                            val triggerRange = triggerRangeText.replace(',', '.').toDoubleOrNull() ?: selected.triggerRange
                            val delaySeconds = delaySecondsText.replace(',', '.').toDoubleOrNull() ?: selected.delaySeconds
                            val detectionRange = detectionRangeText.replace(',', '.').toDoubleOrNull() ?: selected.detectionRange
                            val fovDegrees = fovDegreesText.replace(',', '.').toDoubleOrNull() ?: selected.fovDegrees
                            val guardRadius = guardRadiusText.replace(',', '.').toDoubleOrNull() ?: selected.guardRadius
                            val thickness = thicknessText.replace(',', '.').toDoubleOrNull() ?: selected.thickness
                            val error = onEdit {
                                it.updateBlock(
                                    index, selectedBlockType, width, height, angle, offsetX, offsetY,
                                    keyId = keyIdText.trim().ifBlank { if (selectedBlockType == BlockType.Key) "main-key" else "" },
                                    doorOpen = if (selectedBlockType == BlockType.Door) selected.doorOpen else null,
                                    dangerous = if (selectedBlockType == BlockType.Teleporter) selected.dangerous else null,
                                    cooldownSteps = if (selectedBlockType == BlockType.Teleporter) cooldown else null,
                                    autoPickup = if (selectedBlockType == BlockType.Crate) selected.autoPickup else null,
                                    maximumImpulse = if (selectedBlockType == BlockType.Crate) impulse else null,
                                    teleporterPairId = if (selectedBlockType == BlockType.Teleporter) teleporterPairIdText else null,
                                    route = route,
                                    speed = if (selectedBlockType == BlockType.MovingObstacle || selectedBlockType == BlockType.Enemy) speed else null,
                                    loop = if (selectedBlockType == BlockType.MovingObstacle || selectedBlockType == BlockType.Enemy) loopEnabled else null,
                                    radius = if (selectedBlockType in setOf(BlockType.Trap, BlockType.Hazard, BlockType.SafeZone, BlockType.Enemy)) radius else null,
                                    damage = if (selectedBlockType in setOf(BlockType.Trap, BlockType.Hazard)) damage else null,
                                    triggerMode = if (selectedBlockType in setOf(BlockType.Trap, BlockType.Hazard)) triggerModeText else null,
                                    triggerRange = if (selectedBlockType in setOf(BlockType.Trap, BlockType.Hazard)) triggerRange else null,
                                    delaySeconds = if (selectedBlockType in setOf(BlockType.Trap, BlockType.Hazard)) delaySeconds else null,
                                    behavior = if (selectedBlockType == BlockType.Enemy) behaviorText else null,
                                    targetEntityId = if (selectedBlockType == BlockType.Enemy || selectedBlockType == BlockType.Teleporter) targetEntityIdText else null,
                                    guardTargetId = if (selectedBlockType == BlockType.Enemy) guardTargetIdText else null,
                                    detectionRange = if (selectedBlockType == BlockType.Enemy) detectionRange else null,
                                    fovDegrees = if (selectedBlockType == BlockType.Enemy) fovDegrees else null,
                                    guardRadius = if (selectedBlockType == BlockType.Enemy) guardRadius else null,
                                    objective = if (selectedBlockType == BlockType.Enemy) objectiveText else null,
                                    thickness = if (selectedBlockType == BlockType.Path) thickness else null,
                                    color = if (selectedBlockType == BlockType.Floor || selectedBlockType == BlockType.Path) colorText else null,
                                )
                            }
                            report(error)
                            if (error == null) rotationText = angle.toString()
                        }
            }
            Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                if (selected.type == BlockType.Enemy) {
                    val enemyColor = Color(0xFFB84C54)
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(14.dp),
                        color = enemyColor.copy(alpha = 0.12f),
                        border = BorderStroke(1.5.dp, enemyColor),
                    ) {
                        Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text("● Inimigo ${index + 1}", style = MaterialTheme.typography.titleMedium, color = enemyColor, fontWeight = FontWeight.Bold)
                            Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                FilterChip(selected = behaviorText == "patrol", onClick = { behaviorText = "patrol" }, label = { Text("Patrulha") })
                                FilterChip(selected = behaviorText == "pursue", onClick = { behaviorText = "pursue" }, label = { Text("Perseguir") })
                                FilterChip(selected = behaviorText == "guard", onClick = { behaviorText = "guard" }, label = { Text("Proteger") })
                                if (behaviorText == "patrol") {
                                    FilterChip(
                                        selected = loopEnabled,
                                        onClick = { loopEnabled = !loopEnabled },
                                        label = { Text(if (loopEnabled) "Em ciclo" else "Vai e volta") },
                                    )
                                }
                            }
                            val decimal = KeyboardOptions(keyboardType = KeyboardType.Decimal)
                            val numeric: (String) -> String = { v -> v.filter { ch -> ch.isDigit() || ch == '.' || ch == ',' }.take(8) }
                            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                OutlinedTextField(radiusText, { radiusText = numeric(it) }, label = { Text("Raio", maxLines = 1) }, singleLine = true, keyboardOptions = decimal, modifier = Modifier.weight(1f))
                                OutlinedTextField(speedText, { speedText = numeric(it) }, label = { Text("Veloc.", maxLines = 1) }, singleLine = true, keyboardOptions = decimal, modifier = Modifier.weight(1f))
                                OutlinedTextField(detectionRangeText, { detectionRangeText = numeric(it) }, label = { Text("Detecção", maxLines = 1) }, singleLine = true, keyboardOptions = decimal, modifier = Modifier.weight(1f))
                            }
                            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                OutlinedTextField(fovDegreesText, { fovDegreesText = numeric(it) }, label = { Text("Visão °", maxLines = 1) }, singleLine = true, keyboardOptions = decimal, modifier = Modifier.weight(1f))
                                OutlinedTextField(guardRadiusText, { guardRadiusText = numeric(it) }, label = { Text("Guarda", maxLines = 1) }, singleLine = true, keyboardOptions = decimal, modifier = Modifier.weight(1f))
                                OutlinedTextField(objectiveText, { objectiveText = it.take(80) }, label = { Text("Objetivo", maxLines = 1) }, singleLine = true, modifier = Modifier.weight(1f))
                            }
                            if (behaviorText == "patrol" || routeText.isNotBlank()) {
                                OutlinedTextField(
                                    routeText, { routeText = it.take(1200) },
                                    label = { Text("Rota (coluna,linha; coluna,linha)") },
                                    placeholder = { Text("2,2; 6,2; 6,6") },
                                    supportingText = { Text("Patrulha exige 2 pontos diferentes. Ou use “Editar rota visualmente”.") },
                                    modifier = Modifier.fillMaxWidth(),
                                )
                            }
                            if (behaviorText == "pursue" || behaviorText == "guard") {
                                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                    OutlinedTextField(
                                        targetEntityIdText, { targetEntityIdText = it.take(100) },
                                        label = { Text("Alvo (start, goal, \$agent…)", maxLines = 1) },
                                        singleLine = true, modifier = Modifier.weight(1f),
                                    )
                                    if (behaviorText == "guard") {
                                        OutlinedTextField(
                                            guardTargetIdText, { guardTargetIdText = it.take(100) },
                                            label = { Text("Protegido (ID)", maxLines = 1) },
                                            singleLine = true, modifier = Modifier.weight(1f),
                                        )
                                    }
                                }
                            }
                            Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                OutlinedButton(onClick = {
                                    sensorEditIndex = null
                                    routeEditIndex = index
                                    routeEditPoints = selected.route
                                    tool = Tool.Route
                                }) { Text("Editar rota", maxLines = 1, softWrap = false) }
                                OutlinedButton(onClick = {
                                    routeEditIndex = null
                                    routeEditPoints = emptyList()
                                    sensorEditIndex = index
                                    sensorEditMode = SensorEditMode.Range
                                    tool = Tool.Sensor
                                }) { Text("Editar sensor", maxLines = 1, softWrap = false) }
                                Button(onClick = applyProperties) { Text("Aplicar inimigo", maxLines = 1, softWrap = false) }
                            }
                        }
                    }
                }
                if (selected.type == BlockType.MovingObstacle) {
                    TextButton(onClick = {
                        sensorEditIndex = null
                        routeEditIndex = index
                        routeEditPoints = selected.route
                        tool = Tool.Route
                    }) { Text("Editar rota visualmente") }
                }
                TextButton(onClick = { beginRuleEdit(index, null) }) {
                    Text("Gatilhos e conexões (${selected.rules.size})")
                }
                Text("Propriedades do bloco", style = MaterialTheme.typography.labelLarge)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                    OutlinedTextField(
                        widthText, { widthText = it.filter(Char::isDigit).take(4) },
                        label = { Text("Largura") }, singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                        modifier = Modifier.weight(1f),
                    )
                    Text("×")
                    OutlinedTextField(
                        heightText, { heightText = it.filter(Char::isDigit).take(4) },
                        label = { Text("Altura") }, singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                        modifier = Modifier.weight(1f),
                    )
                    if (!selected.type.circular) {
                        OutlinedTextField(
                            rotationText, { rotationText = it.filter { ch -> ch.isDigit() || ch == '.' || ch == ',' }.take(8) },
                            label = { Text("Ângulo °") }, singleLine = true,
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                            modifier = Modifier.weight(1f),
                        )
                    }
                    }
                    Button(onClick = applyProperties, modifier = Modifier.fillMaxWidth()) { Text("Aplicar") }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                    OutlinedTextField(
                        offsetXText, { offsetXText = it.filter { ch -> ch.isDigit() || ch == '.' || ch == ',' || ch == '-' }.take(8) },
                        label = { Text("Desloc. X") }, singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                        modifier = Modifier.weight(1f),
                    )
                    OutlinedTextField(
                        offsetYText, { offsetYText = it.filter { ch -> ch.isDigit() || ch == '.' || ch == ',' || ch == '-' }.take(8) },
                        label = { Text("Desloc. Y") }, singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                        modifier = Modifier.weight(1f),
                    )
                }
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                    TextButton(onClick = {
                        val angle = (selected.rotationDegrees + 345.0) % 360.0
                        val error = onEdit { it.updateBlock(index, selected.type, selected.w, selected.h, angle) }
                        report(error)
                        if (error == null) rotationText = angle.toString()
                    }) { Text("−15°") }
                    TextButton(onClick = {
                        val angle = (selected.rotationDegrees + 15.0) % 360.0
                        val error = onEdit { it.updateBlock(index, selected.type, selected.w, selected.h, angle) }
                        report(error)
                        if (error == null) rotationText = angle.toString()
                    }) { Text("+15°") }
                    TextButton(onClick = {
                        val error = onEdit { it.updateBlock(index, selected.type, selected.w, selected.h, 0.0) }
                        report(error)
                        if (error == null) rotationText = "0"
                    }, enabled = selected.rotationDegrees != 0.0) { Text("Zerar ângulo") }
                }
                when (selectedBlockType) {
                    BlockType.Key, BlockType.Door -> {
                        OutlinedTextField(
                            keyIdText, { keyIdText = it.take(64) },
                            label = { Text("ID da chave exigida/emitida") }, singleLine = true,
                            modifier = Modifier.fillMaxWidth(),
                        )
                        if (selectedBlockType == BlockType.Door) {
                            FilterChip(
                                selected = selected.doorOpen,
                                onClick = { report(onEdit { it.updateBlock(index, selectedBlockType, selected.w, selected.h, doorOpen = !selected.doorOpen) }) },
                                label = { Text(if (selected.doorOpen) "Porta aberta" else "Porta fechada") },
                            )
                        }
                    }
                    BlockType.Teleporter -> {
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                            OutlinedTextField(
                                cooldownText, { cooldownText = it.filter(Char::isDigit).take(5) },
                                label = { Text("Recarga (passos)") }, singleLine = true,
                                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                                modifier = Modifier.weight(1f),
                            )
                            FilterChip(
                                selected = selected.dangerous,
                                onClick = { report(onEdit { it.updateBlock(index, selectedBlockType, selected.w, selected.h, dangerous = !selected.dangerous) }) },
                                label = { Text(if (selected.dangerous) "Destino perigoso" else "Destino seguro") },
                            )
                        }
                        Text(
                            if (selected.targetEntityId.isNotBlank()) "Destino atual: ${selected.targetEntityId}" else "Escolha outro teletransportador pelo ID:",
                            style = MaterialTheme.typography.labelSmall,
                        )
                        if (selected.targetEntityId.isNotBlank()) {
                            Button(onClick = {
                                report(onEdit { it.unlinkTeleporter(index) })
                                targetEntityIdText = ""
                            }) { Text("Desvincular destino") }
                        } else if (selected.teleporterPairId.isBlank()) {
                            draft.blocks.forEachIndexed { candidateIndex, candidate ->
                                if (candidateIndex != index && candidate.type == BlockType.Teleporter &&
                                    candidate.teleporterPairId.isBlank() && candidate.targetEntityId.isBlank()) {
                                    val candidateId = "block-" + (candidateIndex + 1).toString().padStart(4, '0')
                                    FilterChip(
                                        selected = false,
                                        onClick = {
                                            val error = onEdit { it.linkTeleporters(index, candidateIndex) }
                                            report(error)
                                            if (error == null) {
                                                targetEntityIdText = candidateId
                                                teleporterPairIdText = ""
                                            }
                                        },
                                        label = { Text(candidateId) },
                                    )
                                }
                            }
                        }
                        if (selected.targetEntityId.isBlank()) {
                            OutlinedTextField(
                                teleporterPairIdText, { teleporterPairIdText = it.take(64) },
                                label = { Text("Ou ID manual do par (ex.: portal-a)") }, singleLine = true,
                                modifier = Modifier.fillMaxWidth(),
                            )
                            Text("O vínculo por ID seleciona dois destinos recíprocos. O ID manual continua disponível para compatibilidade; sem IDs, o núcleo mantém o pareamento por ordem.", style = MaterialTheme.typography.labelSmall)
                        }
                    }
                    BlockType.Crate -> {
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                            OutlinedTextField(
                                impulseText, { impulseText = it.filter { ch -> ch.isDigit() || ch == '.' || ch == ',' }.take(8) },
                                label = { Text("Impulso máximo") }, singleLine = true,
                                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                                modifier = Modifier.weight(1f),
                            )
                            FilterChip(
                                selected = selected.autoPickup,
                                onClick = { report(onEdit { it.updateBlock(index, selectedBlockType, selected.w, selected.h, autoPickup = !selected.autoPickup) }) },
                                label = { Text(if (selected.autoPickup) "Coleta automática" else "Coleta manual") },
                            )
                        }
                    }
                    BlockType.MovingObstacle -> {
                        OutlinedTextField(
                            routeText, { routeText = it.take(1200) },
                            label = { Text("Rota (coluna,linha; coluna,linha)") },
                            placeholder = { Text("2,2; 6,2; 6,6") },
                            supportingText = { Text("Use centros de quadrados, coordenadas a partir de 1. São necessários dois pontos diferentes.") },
                            modifier = Modifier.fillMaxWidth(),
                        )
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                            OutlinedTextField(
                                speedText, { speedText = it.filter { ch -> ch.isDigit() || ch == '.' || ch == ',' }.take(8) },
                                label = { Text("Velocidade") }, singleLine = true,
                                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                                modifier = Modifier.weight(1f),
                            )
                            FilterChip(
                                selected = loopEnabled,
                                onClick = { loopEnabled = !loopEnabled },
                                label = { Text(if (loopEnabled) "Rota em ciclo" else "Vai e volta") },
                            )
                        }
                    }
                    BlockType.Floor -> {
                        OutlinedTextField(
                            colorText, { colorText = it.filter { ch -> ch == '#' || ch.isDigit() || ch.lowercaseChar() in 'a'..'f' }.take(7) },
                            label = { Text("Cor hexadecimal (#RRGGBB)") },
                            supportingText = { Text("Cor visual do piso. Ex.: #39434f.") },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth(),
                        )
                    }
                    BlockType.Path -> {
                        OutlinedTextField(
                            thicknessText, { thicknessText = it.filter { ch -> ch.isDigit() || ch == '.' || ch == ',' }.take(8) },
                            label = { Text("Espessura contínua") },
                            supportingText = { Text("Largura do caminho em unidades do mundo. Ex.: 0,25; 0,5; 0,8.") },
                            singleLine = true,
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                            modifier = Modifier.fillMaxWidth(),
                        )
                        OutlinedTextField(
                            colorText, { colorText = it.filter { ch -> ch == '#' || ch.isDigit() || ch.lowercaseChar() in 'a'..'f' }.take(7) },
                            label = { Text("Cor hexadecimal (#RRGGBB)") }, singleLine = true,
                            modifier = Modifier.fillMaxWidth(),
                        )
                    }
                    BlockType.Enemy -> Unit // painel próprio, em destaque, no topo
                    BlockType.Trap, BlockType.Hazard -> {
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                            OutlinedTextField(
                                radiusText, { radiusText = it.filter { ch -> ch.isDigit() || ch == '.' || ch == ',' }.take(8) },
                                label = { Text("Raio") }, singleLine = true,
                                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                                modifier = Modifier.weight(1f),
                            )
                            OutlinedTextField(
                                damageText, { damageText = it.filter { ch -> ch.isDigit() || ch == '.' || ch == ',' }.take(8) },
                                label = { Text("Dano") }, singleLine = true,
                                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                                modifier = Modifier.weight(1f),
                            )
                        }
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                            FilterChip(selected = triggerModeText == "contact", onClick = { triggerModeText = "contact" }, label = { Text("Contato") })
                            FilterChip(selected = triggerModeText == "proximity", onClick = { triggerModeText = "proximity" }, label = { Text("Proximidade") })
                            FilterChip(selected = triggerModeText == "timed", onClick = { triggerModeText = "timed" }, label = { Text("Temporizado") })
                        }
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                            OutlinedTextField(
                                triggerRangeText, { triggerRangeText = it.filter { ch -> ch.isDigit() || ch == '.' || ch == ',' }.take(8) },
                                label = { Text("Alcance") }, singleLine = true,
                                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                                modifier = Modifier.weight(1f),
                            )
                            OutlinedTextField(
                                delaySecondsText, { delaySecondsText = it.filter { ch -> ch.isDigit() || ch == '.' || ch == ',' }.take(8) },
                                label = { Text("Atraso (s)") }, singleLine = true,
                                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                                modifier = Modifier.weight(1f),
                            )
                        }
                    }
                    BlockType.SafeZone -> {
                        OutlinedTextField(
                            radiusText, { radiusText = it.filter { ch -> ch.isDigit() || ch == '.' || ch == ',' }.take(8) },
                            label = { Text("Raio da zona segura") }, singleLine = true,
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                            modifier = Modifier.fillMaxWidth(),
                        )
                    }
                    else -> Unit
                }
                Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    BlockType.values().forEach { type ->
                        FilterChip(
                            selected = selectedBlockType == type,
                            onClick = {
                                selectedBlockType = type
                                val defaultRadius = when (type) {
                                    BlockType.Trap -> maxOf(0.5, minOf(selected.w, selected.h) / 2.0)
                                    BlockType.Hazard, BlockType.SafeZone -> maxOf(0.75, minOf(selected.w, selected.h) / 2.0)
                                    BlockType.Enemy -> 0.4
                                    else -> selected.radius
                                }
                                if (type == BlockType.Path) thicknessText = "0.25"
                                if (type == BlockType.Floor) colorText = "#39434f"
                                if (type == BlockType.Path) colorText = "#596675"
                                if (type in setOf(BlockType.Trap, BlockType.Hazard, BlockType.SafeZone)) {
                                    radiusText = defaultRadius.toString()
                                }
                            },
                            label = { Text(type.label) },
                        )
                    }
                }
                Text(
                    "Posição: ${selected.col + 1}, ${selected.row + 1} · Rotação: ${selected.rotationDegrees}°",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
        if (tool.blockType() == BlockType.Path) {
            OutlinedTextField(
                value = thicknessText,
                onValueChange = { thicknessText = it.filter { ch -> ch.isDigit() || ch == '.' || ch == ',' }.take(8) },
                label = { Text("Espessura do caminho") },
                supportingText = { Text("Toque cria um segmento curto; arraste cria um caminho reto entre os centros das células.") },
                singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                modifier = Modifier.fillMaxWidth(),
            )
        } else if (tool.blockType() != null) {
            val numbers = KeyboardOptions(keyboardType = KeyboardType.Number)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                OutlinedTextField(
                    widthText, { widthText = it.filter(Char::isDigit).take(4) }, label = { Text("Largura") },
                    singleLine = true, keyboardOptions = numbers, modifier = Modifier.width(100.dp),
                )
                Text("×")
                OutlinedTextField(
                    heightText, { heightText = it.filter(Char::isDigit).take(4) }, label = { Text("Altura") },
                    singleLine = true, keyboardOptions = numbers, modifier = Modifier.width(100.dp),
                )
                Text(
                    "Toque = bloco desse tamanho. Arraste = retângulo livre.",
                    style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.weight(1f),
                )
            }
        }
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text("Camadas", style = MaterialTheme.typography.labelLarge)
            LazyRow(
                Modifier.weight(1f).padding(horizontal = 6.dp),
                horizontalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                items(draft.layers.sortedBy { it.order }) { layer ->
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        FilterChip(
                            selected = draft.activeLayerId == layer.id,
                            onClick = { report(onEdit { it.setActiveLayer(layer.id) }) },
                            label = { Text(layer.name, maxLines = 1) },
                        )
                        Row(horizontalArrangement = Arrangement.spacedBy(0.dp)) {
                            TextButton(
                                onClick = { report(onEdit { it.moveLayer(layer.id, -1) }) },
                                enabled = layer.id != "default" && layer.order > 1,
                                contentPadding = androidx.compose.foundation.layout.PaddingValues(horizontal = 3.dp, vertical = 0.dp),
                            ) { Text("↑") }
                            TextButton(
                                onClick = { report(onEdit { it.moveLayer(layer.id, 1) }) },
                                enabled = layer.id != "default" && layer.order < draft.layers.maxOf { it.order },
                                contentPadding = androidx.compose.foundation.layout.PaddingValues(horizontal = 3.dp, vertical = 0.dp),
                            ) { Text("↓") }
                            TextButton(
                                onClick = { report(onEdit { it.updateLayer(layer.id, visible = !layer.visible) }) },
                                contentPadding = androidx.compose.foundation.layout.PaddingValues(horizontal = 3.dp, vertical = 0.dp),
                            ) { Text(if (layer.visible) "Ocultar" else "Mostrar") }
                            TextButton(
                                onClick = { report(onEdit { it.updateLayer(layer.id, locked = !layer.locked) }) },
                                contentPadding = androidx.compose.foundation.layout.PaddingValues(horizontal = 3.dp, vertical = 0.dp),
                            ) { Text(if (layer.locked) "Desbloquear" else "Bloquear") }
                            if (layer.id != "default") {
                                TextButton(
                                    onClick = { layerToDeleteId = layer.id },
                                    contentPadding = androidx.compose.foundation.layout.PaddingValues(horizontal = 3.dp, vertical = 0.dp),
                                ) { Text("Excluir") }
                            }
                        }
                    }
                }
            }
            TextButton(onClick = { newLayerName = ""; showLayerDialog = true }) { Text("+") }
        }
        Text("Hierarquia de entidades · ${draft.blocks.size}", style = MaterialTheme.typography.labelLarge)
        LazyVerticalGrid(
            columns = GridCells.Adaptive(minSize = 96.dp),
            modifier = Modifier.fillMaxWidth().heightIn(max = 260.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp),
            horizontalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            gridItems(
                hierarchyRows,
                key = { it.key },
                span = { row ->
                    if (row.groupId != null && row.blockIndex == null) GridItemSpan(maxLineSpan) else GridItemSpan(1)
                },
            ) { row ->
                if (row.groupId != null && row.blockIndex == null) {
                    Row(
                        Modifier.fillMaxWidth().padding(start = 2.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(5.dp),
                    ) {
                        TextButton(onClick = {
                            expandedGroupIds = if (row.groupId in expandedGroupIds) {
                                expandedGroupIds - row.groupId
                            } else expandedGroupIds + row.groupId
                        }) { Text(if (row.groupId in expandedGroupIds) "▾" else "▸") }
                        Text("Grupo ${row.groupId} · ${row.members.size}", modifier = Modifier.weight(1f))
                        TextButton(onClick = {
                            tool = Tool.Select
                            selectedPoint = null
                            routeEditIndex = null
                            routeEditPoints = emptyList()
                            sensorEditIndex = null
                            selectedBlockIndices = row.members.filter { draft.isVisible(draft.blocks[it]) && !draft.isLocked(draft.blocks[it]) }
                        }) { Text("Selecionar") }
                    }
                } else {
                    val index = row.blockIndex ?: return@gridItems
                    val block = draft.blocks[index]
                    val broken = draft.brokenReferenceCount(index)
                    Row(
                        Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        FilterChip(
                            modifier = Modifier.fillMaxWidth(),
                            selected = index in selectedBlockIndices,
                            enabled = draft.isVisible(block) && !draft.isLocked(block),
                            onClick = {
                                tool = Tool.Select
                                selectedPoint = null
                                routeEditIndex = null
                                routeEditPoints = emptyList()
                                sensorEditIndex = null
                                selectedBlockIndices = block.groupId?.let { groupId ->
                                    draft.blocks.indices.filter { memberIndex ->
                                        draft.blocks[memberIndex].groupId == groupId &&
                                            draft.isVisible(draft.blocks[memberIndex]) &&
                                            !draft.isLocked(draft.blocks[memberIndex])
                                    }
                                } ?: listOf(index)
                                loadBlockFields(block)
                            },
                            label = {
                                Text(
                                    (if (row.groupId != null) "↳ " else "") + "${index + 1}. ${block.type.label}" + if (broken > 0) " ⚠ $broken" else "",
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis,
                                    style = MaterialTheme.typography.labelMedium,
                                )
                            },
                        )
                    }
                }
            }
        }
        }
    }
    if (showIssues) {
        AlertDialog(
            onDismissRequest = { showIssues = false },
            title = { Text("Falta pouco para salvar") },
            text = {
                Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    if (issues.isEmpty()) Text("Tudo certo! Pode salvar.")
                    issues.forEach { issue ->
                        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                            Text(issue.message, modifier = Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium)
                            val blockIndex = issue.blockIndex
                            val block = blockIndex?.let { draft.blocks.getOrNull(it) }
                            if (blockIndex != null && block != null) {
                                TextButton(onClick = {
                                    showIssues = false
                                    selectedPoint = null
                                    sensorEditIndex = null
                                    loadBlockFields(block)
                                    selectedBlockIndices = listOf(blockIndex)
                                    if (issue.needsRoute) {
                                        routeEditIndex = blockIndex
                                        routeEditPoints = block.route
                                        tool = Tool.Route
                                        onNotify("Toque na grade para marcar os pontos da rota e depois em Aplicar rota.")
                                    } else {
                                        routeEditIndex = null
                                        routeEditPoints = emptyList()
                                        tool = Tool.Select
                                    }
                                }) { Text(if (issue.needsRoute) "Definir rota" else "Corrigir") }
                            }
                        }
                    }
                }
            },
            confirmButton = { TextButton(onClick = { showIssues = false }) { Text("Fechar") } },
        )
    }
    if (showElementCatalog) {
        AlertDialog(
            onDismissRequest = { showElementCatalog = false },
            title = { Text("Biblioteca de elementos") },
            text = {
                if (catalogLoading) {
                    Text("Carregando catálogo do núcleo…")
                } else if (catalog.isEmpty()) {
                    Text("O catálogo não está disponível no momento.")
                } else {
                    LazyColumn(Modifier.heightIn(max = 440.dp)) {
                        items(catalog, key = { it.entityType }) { element ->
                            val toolForElement = toolForCatalogElement(element.entityType)
                            Column(Modifier.fillMaxWidth().padding(vertical = 6.dp)) {
                                Row(
                                    Modifier.fillMaxWidth(),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                ) {
                                    Row(
                                        Modifier.weight(1f),
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                                    ) {
                                        Text(
                                            if (element.shape == "circle") "●" else "■",
                                            color = parseEditorColor(element.previewColor, MaterialTheme.colorScheme.onSurface),
                                            style = MaterialTheme.typography.titleLarge,
                                        )
                                        Column(Modifier.weight(1f)) {
                                            Text(element.label, style = MaterialTheme.typography.titleSmall)
                                        Text(
                                            "${element.category} · ${element.shape}",
                                            style = MaterialTheme.typography.bodySmall,
                                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        )
                                        }
                                    }
                                    if (toolForElement != null) {
                                        Button(onClick = {
                                            tool = toolForElement
                                            selectedBlockIndices = emptyList()
                                            selectedPoint = null
                                            showElementCatalog = false
                                        }) { Text("Usar") }
                                    } else {
                                        Text(
                                            "Em integração",
                                            style = MaterialTheme.typography.labelSmall,
                                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        )
                                    }
                                }
                                if (element.properties.isNotEmpty()) {
                                    Text(
                                        element.properties.joinToString(" · ") { spec ->
                                            buildString {
                                                append(spec.key)
                                                append(": ")
                                                append(spec.valueType)
                                                if (spec.required) append(" *")
                                                if (spec.hasDefault && spec.defaultJson != null) {
                                                    append(" = ")
                                                    append(spec.defaultJson)
                                                }
                                            }
                                        },
                                        style = MaterialTheme.typography.bodySmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    )
                                }
                            }
                        }
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = { showElementCatalog = false }) { Text("Fechar") }
            },
        )
    }
    if (showHelp) {
        AlertDialog(
            onDismissRequest = { showHelp = false },
            title = { Text("Ajuda do editor · ${tool.label}") },
            text = {
                Column(
                    Modifier.heightIn(max = 540.dp).verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Text(editorToolHelp(tool), style = MaterialTheme.typography.bodyMedium)
                    HorizontalDivider()
                    Text("Fluxo rápido", style = MaterialTheme.typography.titleSmall)
                    Text("1. Defina A e B na grade. 2. Escolha uma ferramenta e desenhe ou selecione entidades. 3. Use o inspetor para ajustar propriedades. 4. Salve a fase ou abra Testar fase para validar o rascunho sem persistir.")
                    Text("Seleção e grupos", style = MaterialTheme.typography.titleSmall)
                    Text("Toque em blocos para selecionar. Grupos podem ser expandidos na hierarquia e selecionados como unidade. Alinhar, distribuir, duplicar, girar e agrupar atuam sobre a seleção.")
                    Text("Camadas", style = MaterialTheme.typography.titleSmall)
                    Text("Escolha a camada ativa, oculte ou bloqueie camadas. Use ↑/↓ para reordenar. Excluir uma camada move seus blocos para Principal; Principal não pode ser excluída.")
                    Text("Modelos", style = MaterialTheme.typography.titleSmall)
                    Text("Selecione blocos e use Salvar como modelo. Em Modelos, escolha Inserir e toque na grade para definir a âncora.")
                    Text("Rotas e sensores", style = MaterialTheme.typography.titleSmall)
                    Text("Obstáculos móveis/inimigos permitem editar rota visualmente. Inimigos também permitem ajustar raio e campo de visão arrastando no canvas.")
                    Text("Gatilhos e eventos", style = MaterialTheme.typography.titleSmall)
                    Text("Use Gatilhos e conexões no inspetor para criar condições e ações. Linhas tracejadas ligam eventos emitidos a condições que recebem o mesmo nome.")
                    Text("Referências", style = MaterialTheme.typography.titleSmall)
                    Text("Avisos ⚠ na hierarquia indicam alvos ausentes ou pares de teletransportadores incompletos. Corrija as referências antes de salvar.")
                    Text("Playtest", style = MaterialTheme.typography.titleSmall)
                    Text("Testar fase abre uma sessão temporária do rascunho. Execute, pause, avance um tick, mova o agente, inspecione entidades ou reinicie. Voltar ao editor encerra a sessão.")
                }
            },
            confirmButton = {
                TextButton(onClick = { showHelp = false }) { Text("Fechar") }
            },
        )
    }
    if (showRuleEditor && ruleEditorBlockIndex != null) {
        val index = ruleEditorBlockIndex!!
        val block = draft.blocks.getOrNull(index)
        if (block != null) {
            val rules = block.rules
            AlertDialog(
                onDismissRequest = {
                    showRuleEditor = false
                    ruleEditorBlockIndex = null
                },
                title = { Text("Gatilhos e conexões · bloco ${index + 1}") },
                text = {
                    Column(
                        Modifier.heightIn(max = 540.dp).verticalScroll(rememberScrollState()),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        Text("Regras existentes", style = MaterialTheme.typography.labelLarge)
                        if (rules.isEmpty()) {
                            Text("Nenhuma regra configurada.")
                        } else {
                            rules.forEachIndexed { ruleIndex, rule ->
                                Row(
                                    Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.spacedBy(4.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                ) {
                                    Column(Modifier.weight(1f)) {
                                        Text("${ruleIndex + 1}. ${rule.condition.type}", style = MaterialTheme.typography.bodyMedium)
                                        Text("${rule.actions.size} ação(ões) · ${if (rule.once) "uma vez" else "repetível"}", style = MaterialTheme.typography.bodySmall)
                                    }
                                    TextButton(onClick = { beginRuleEdit(index, ruleIndex) }) { Text("Editar") }
                                    TextButton(onClick = {
                                        val updatedRules = rules.filterIndexed { itemIndex, _ -> itemIndex != ruleIndex }
                                        val error = onEdit {
                                            it.updateBlock(index, block.type, block.w, block.h, rules = updatedRules)
                                        }
                                        report(error)
                                        if (error == null && ruleEditIndex == ruleIndex) beginRuleEdit(index, null)
                                    }) { Text("Excluir") }
                                }
                            }
                        }
                        TextButton(onClick = { beginRuleEdit(index, null) }) { Text("＋ Nova regra") }
                        Text("Quando", style = MaterialTheme.typography.labelLarge)
                        LazyRow(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                            items(listOf(
                                "proximity" to "Proximidade",
                                "has_item" to "Possui item",
                                "event" to "Evento recebido",
                            )) { (type, label) ->
                                FilterChip(
                                    selected = ruleConditionType == type,
                                    onClick = { ruleConditionType = type },
                                    label = { Text(label) },
                                )
                            }
                        }
                        when (ruleConditionType) {
                            "proximity" -> {
                                OutlinedTextField(
                                    value = ruleConditionTarget,
                                    onValueChange = { ruleConditionTarget = it.take(80) },
                                    label = { Text("Alvo de proximidade") },
                                    supportingText = { Text("Use \$agent ou um ID, por exemplo block-0002.") },
                                    singleLine = true,
                                )
                                OutlinedTextField(
                                    value = ruleConditionRadius,
                                    onValueChange = { ruleConditionRadius = it.filter { ch -> ch.isDigit() || ch == '.' || ch == ',' }.take(10) },
                                    label = { Text("Raio") },
                                    singleLine = true,
                                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                                )
                            }
                            "has_item" -> OutlinedTextField(
                                value = ruleConditionItem,
                                onValueChange = { ruleConditionItem = it.take(80) },
                                label = { Text("ID do item") },
                                singleLine = true,
                            )
                            "event" -> {
                                OutlinedTextField(
                                    value = ruleConditionEvent,
                                    onValueChange = { ruleConditionEvent = it.take(100) },
                                    label = { Text("Nome do evento") },
                                    singleLine = true,
                                )
                                OutlinedTextField(
                                    value = ruleConditionSource,
                                    onValueChange = { ruleConditionSource = it.take(80) },
                                    label = { Text("Origem do evento (opcional)") },
                                    singleLine = true,
                                )
                            }
                        }
                        Text("Então executar", style = MaterialTheme.typography.labelLarge)
                        LazyRow(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                            items(listOf(
                                "set_state" to "Mudar estado",
                                "emit_event" to "Emitir evento",
                                "open_door" to "Porta",
                                "activate_entity" to "Ativar",
                                "pickup" to "Coletar",
                                "drop_carried" to "Soltar",
                                "push" to "Empurrar",
                                "neutralize" to "Neutralizar",
                            )) { (type, label) ->
                                FilterChip(
                                    selected = ruleActionType == type,
                                    onClick = { ruleActionType = type },
                                    label = { Text(label) },
                                )
                            }
                        }
                        when (ruleActionType) {
                            "set_state" -> {
                                LazyRow(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                                    items(listOf("inactive", "active", "alert", "defeated", "completed")) { state ->
                                        FilterChip(
                                            selected = ruleActionState == state,
                                            onClick = { ruleActionState = state },
                                            label = { Text(state) },
                                        )
                                    }
                                }
                            }
                            "emit_event" -> OutlinedTextField(
                                value = ruleActionEvent,
                                onValueChange = { ruleActionEvent = it.take(100) },
                                label = { Text("Evento a emitir") },
                                singleLine = true,
                            )
                            "open_door" -> {
                                OutlinedTextField(
                                    value = ruleActionTarget,
                                    onValueChange = { ruleActionTarget = it.take(80) },
                                    label = { Text("ID da porta") },
                                    singleLine = true,
                                )
                                Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                                    FilterChip(selected = ruleActionFlag, onClick = { ruleActionFlag = true }, label = { Text("Abrir") })
                                    FilterChip(selected = !ruleActionFlag, onClick = { ruleActionFlag = false }, label = { Text("Fechar") })
                                }
                            }
                            "activate_entity" -> {
                                OutlinedTextField(
                                    value = ruleActionTarget,
                                    onValueChange = { ruleActionTarget = it.take(80) },
                                    label = { Text("ID da entidade") },
                                    singleLine = true,
                                )
                                Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                                    FilterChip(selected = ruleActionFlag, onClick = { ruleActionFlag = true }, label = { Text("Ativar") })
                                    FilterChip(selected = !ruleActionFlag, onClick = { ruleActionFlag = false }, label = { Text("Desativar") })
                                }
                            }
                            "push", "neutralize" -> {
                                OutlinedTextField(
                                    value = ruleActionTarget,
                                    onValueChange = { ruleActionTarget = it.take(80) },
                                    label = { Text("ID da entidade-alvo") },
                                    singleLine = true,
                                )
                                if (ruleActionType == "push") {
                                    OutlinedTextField(
                                        value = ruleActionImpulse,
                                        onValueChange = { ruleActionImpulse = it.filter { ch -> ch.isDigit() || ch == '.' || ch == ',' }.take(10) },
                                        label = { Text("Impulso") },
                                        singleLine = true,
                                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                                    )
                                }
                            }
                        }
                        if (ruleAdditionalActions.isNotEmpty()) {
                            Text(
                                "${ruleAdditionalActions.size} ação(ões) adicional(is) da regra existente será(ão) preservada(s).",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                        FilterChip(
                            selected = ruleOnce,
                            onClick = { ruleOnce = !ruleOnce },
                            label = { Text(if (ruleOnce) "Executar uma vez" else "Permitir repetição") },
                        )
                        Text(
                            "Referências disponíveis: start, goal, " +
                                draft.blocks.indices.joinToString { "block-${(it + 1).toString().padStart(4, '0')}" },
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                },
                confirmButton = {
                    TextButton(onClick = {
                        val condition = when (ruleConditionType) {
                            "proximity" -> {
                                val radius = ruleConditionRadius.replace(',', '.').toDoubleOrNull()
                                if (ruleConditionTarget.isBlank() || radius == null || !radius.isFinite() || radius <= 0.0) {
                                    onNotify("Informe um alvo e raio de proximidade válidos.")
                                    null
                                } else EditorRuleCondition(
                                    type = "proximity",
                                    targetEntityId = ruleConditionTarget.trim(),
                                    radius = radius,
                                )
                            }
                            "has_item" -> if (ruleConditionItem.isBlank()) {
                                onNotify("Informe o ID do item.")
                                null
                            } else EditorRuleCondition(type = "has_item", itemId = ruleConditionItem.trim())
                            "event" -> if (ruleConditionEvent.isBlank()) {
                                onNotify("Informe o nome do evento.")
                                null
                            } else EditorRuleCondition(
                                type = "event",
                                eventName = ruleConditionEvent.trim(),
                                sourceEntityId = ruleConditionSource.trim().takeIf { it.isNotBlank() },
                            )
                            else -> null
                        }
                        val action = when (ruleActionType) {
                            "set_state" -> EditorRuleAction(type = "set_state", state = ruleActionState)
                            "emit_event" -> if (ruleActionEvent.isBlank()) null else EditorRuleAction(
                                type = "emit_event",
                                eventName = ruleActionEvent.trim(),
                                payloadJson = ruleActionPayloadJson,
                            )
                            "open_door" -> if (ruleActionTarget.isBlank()) null else EditorRuleAction(
                                type = "open_door", targetEntityId = ruleActionTarget.trim(), isOpen = ruleActionFlag,
                            )
                            "activate_entity" -> if (ruleActionTarget.isBlank()) null else EditorRuleAction(
                                type = "activate_entity", targetEntityId = ruleActionTarget.trim(), enabled = ruleActionFlag,
                            )
                            "pickup", "drop_carried" -> EditorRuleAction(type = ruleActionType)
                            "push" -> {
                                val impulse = ruleActionImpulse.replace(',', '.').toDoubleOrNull()
                                if (ruleActionTarget.isBlank() || impulse == null || !impulse.isFinite() || impulse < 0.0) null
                                else EditorRuleAction(type = "push", targetEntityId = ruleActionTarget.trim(), impulse = impulse)
                            }
                            "neutralize" -> if (ruleActionTarget.isBlank()) null else EditorRuleAction(
                                type = "neutralize", targetEntityId = ruleActionTarget.trim(),
                            )
                            else -> null
                        }
                        if (condition == null) return@TextButton
                        if (action == null) {
                            onNotify("Preencha os campos da ação selecionada.")
                            return@TextButton
                        }
                        val updatedRule = EditorScenarioRule(
                            condition = condition,
                            actions = listOf(action) + ruleAdditionalActions,
                            once = ruleOnce,
                        )
                        val updatedRules = rules.toMutableList().also { list ->
                            val currentIndex = ruleEditIndex
                            if (currentIndex != null && currentIndex in list.indices) list[currentIndex] = updatedRule
                            else list.add(updatedRule)
                        }
                        val error = onEdit {
                            it.updateBlock(index, block.type, block.w, block.h, rules = updatedRules)
                        }
                        report(error)
                        if (error == null) {
                            showRuleEditor = false
                            ruleEditorBlockIndex = null
                            ruleEditIndex = null
                        }
                    }) { Text("Salvar regra") }
                },
                dismissButton = {
                    TextButton(onClick = {
                        showRuleEditor = false
                        ruleEditorBlockIndex = null
                        ruleEditIndex = null
                    }) { Text("Fechar") }
                },
            )
        }
    }
    if (showPrefabLibrary) {
        AlertDialog(
            onDismissRequest = { showPrefabLibrary = false },
            title = { Text("Modelos reutilizáveis") },
            text = {
                when {
                    prefabsLoading -> Text("Carregando modelos…")
                    prefabs.isEmpty() -> Text("Nenhum modelo salvo ainda. Selecione dois ou mais blocos e use “Salvar como modelo”.")
                    else -> LazyColumn(Modifier.heightIn(max = 440.dp)) {
                        items(prefabs, key = { it.prefabId }) { prefab ->
                            Row(
                                Modifier.fillMaxWidth().padding(vertical = 5.dp),
                                horizontalArrangement = Arrangement.spacedBy(8.dp),
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                Column(Modifier.weight(1f)) {
                                    Text(prefab.name, style = MaterialTheme.typography.titleSmall)
                                    Text(
                                        "${prefab.blockCount} blocos · grade-base ${prefab.cols}×${prefab.rows}",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    )
                                }
                                TextButton(onClick = {
                                    onInsertPrefab(prefab.prefabId)
                                    showPrefabLibrary = false
                                }) { Text("Inserir") }
                                TextButton(onClick = {
                                    prefabToDeleteId = prefab.prefabId
                                }) { Text("Excluir") }
                            }
                        }
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = { showPrefabLibrary = false }) { Text("Fechar") }
            },
        )
    }
    if (prefabToDeleteId != null) {
        AlertDialog(
            onDismissRequest = { prefabToDeleteId = null },
            title = { Text("Excluir modelo?") },
            text = { Text("O modelo será removido da biblioteca do projeto. As fases que já o utilizaram não serão alteradas.") },
            confirmButton = {
                TextButton(onClick = {
                    prefabToDeleteId?.let(onDeletePrefab)
                    prefabToDeleteId = null
                }) { Text("Excluir") }
            },
            dismissButton = {
                TextButton(onClick = { prefabToDeleteId = null }) { Text("Cancelar") }
            },
        )
    }
    if (showSavePrefabDialog) {
        AlertDialog(
            onDismissRequest = { showSavePrefabDialog = false },
            title = { Text("Salvar seleção como modelo") },
            text = {
                OutlinedTextField(
                    value = prefabNameText,
                    onValueChange = { prefabNameText = it.take(80) },
                    label = { Text("Nome do modelo") },
                    singleLine = true,
                )
            },
            confirmButton = {
                TextButton(onClick = {
                    val name = prefabNameText.trim()
                    if (name.isBlank()) {
                        onNotify("Informe um nome para o modelo.")
                    } else {
                        onSavePrefab(name, selectedBlockIndices.filter { it in draft.blocks.indices }.toSet())
                        showSavePrefabDialog = false
                    }
                }) { Text("Salvar") }
            },
            dismissButton = {
                TextButton(onClick = { showSavePrefabDialog = false }) { Text("Cancelar") }
            },
        )
    }
    if (layerToDeleteId != null) {
        val deletingLayer = draft.layers.firstOrNull { it.id == layerToDeleteId }
        if (deletingLayer != null) {
            val affectedBlocks = draft.blocks.count { it.layerId == deletingLayer.id }
            AlertDialog(
                onDismissRequest = { layerToDeleteId = null },
                title = { Text("Excluir camada?") },
                text = {
                    Text(
                        if (affectedBlocks > 0) {
                            "${affectedBlocks} bloco(s) serão movidos para a camada Principal. A camada será removida."
                        } else "A camada será removida do projeto."
                    )
                },
                confirmButton = {
                    TextButton(onClick = {
                        report(onEdit { it.deleteLayer(deletingLayer.id) })
                        layerToDeleteId = null
                    }) { Text("Excluir camada") }
                },
                dismissButton = {
                    TextButton(onClick = { layerToDeleteId = null }) { Text("Cancelar") }
                },
            )
        }
    }
    if (showLayerDialog) {
        AlertDialog(
            onDismissRequest = { showLayerDialog = false },
            title = { Text("Nova camada") },
            text = {
                OutlinedTextField(
                    value = newLayerName,
                    onValueChange = { newLayerName = it.take(40) },
                    label = { Text("Nome da camada") },
                    singleLine = true,
                )
            },
            confirmButton = {
                TextButton(onClick = {
                    val name = newLayerName.trim()
                    if (name.isNotEmpty()) {
                        report(onEdit { it.addLayer(name) })
                        showLayerDialog = false
                    } else onNotify("Informe um nome para a camada.")
                }) { Text("Criar") }
            },
            dismissButton = { TextButton(onClick = { showLayerDialog = false }) { Text("Cancelar") } },
        )
    }
    if (confirmExit) {
        AlertDialog(
            onDismissRequest = { confirmExit = false },
            title = { Text("Descartar a fase?") },
            text = { Text("O que você desenhou ainda não foi salvo e será perdido.") },
            confirmButton = { TextButton(onClick = { confirmExit = false; onExit() }) { Text("Descartar") } },
            dismissButton = { TextButton(onClick = { confirmExit = false }) { Text("Continuar editando") } },
        )
    }
}

private enum class ZoomCommand { In, Out, Fit }

private const val MIN_LINE_SPACING_PX = 14f
private val LineSteps = listOf(1, 5, 10, 50, 100, 500)

/**
 * Grade com zoom e deslocamento. Quadrados em coordenadas de grade (`col`, `row`), pixels = offset + índice × escala.
 * Linhas finas só aparecem quando há espaço (a cada 1, 5, 10… quadrados), para grades grandes continuarem legíveis.
 */
private fun editorToolHelp(tool: Tool): String = when (tool) {
    Tool.Move -> "Mover: arraste o canvas para navegar sem alterar a fase. Use pinça para aproximar ou afastar; solte os gestos para voltar a editar."
    Tool.Select -> "Objetos: toque em blocos para selecionar e arraste para mover. Use a hierarquia para selecionar grupos inteiros; o inspetor edita as propriedades da seleção."
    Tool.SelectCells -> "Células: toque para alternar células individuais ou arraste para selecionar uma região retangular. A seleção é temporária e não altera o conteúdo da fase."
    Tool.Sensor -> "Sensor: selecione um inimigo e abra Editar sensor visualmente no inspetor. Escolha Raio ou Campo de visão, arraste no canvas e toque em Aplicar sensor para gravar."
    Tool.Start -> "Partida A: toque em uma célula livre para definir onde o agente começa. Existe apenas um ponto A; mova-o pela ferramenta Objetos."
    Tool.Goal -> "Chegada B: toque em uma célula livre para definir o objetivo. Existe apenas um ponto B; mova-o pela ferramenta Objetos."
    Tool.Floor -> "Piso: toque ou arraste para criar uma área visual de piso. O piso é um overlay não bloqueante; ajuste cor e dimensões no inspetor."
    Tool.Path -> "Caminho: arraste entre células para criar um segmento contínuo, inclusive diagonal. Ajuste a espessura e a cor no inspetor; caminho é um overlay não bloqueante."
    Tool.Route -> "Rota: selecione um obstáculo móvel ou inimigo e abra Editar rota visualmente. Toque na grade para adicionar pontos; desfaça ou limpe pontos e aplique uma rota com pelo menos dois pontos distintos."
    Tool.Wall -> "Parede: toque para criar uma parede pequena ou arraste para desenhar um retângulo. A parede participa da colisão e pode bloquear a passagem entre A e B."
    Tool.Obstacle -> "Obstáculo: toque ou arraste para posicionar e dimensionar. Use o inspetor para ajustar tamanho, rotação e offsets; confira colisões e alcançabilidade antes de salvar."
    Tool.Platform -> "Plataforma: desenhe a área na grade e ajuste suas dimensões e propriedades no inspetor. Use Testar fase para observar como ela interage com o agente."
    Tool.Trap -> "Armadilha: posicione a entidade e configure no inspetor raio, dano, modo de acionamento (contato, proximidade ou temporizado), alcance e atraso."
    Tool.Hazard -> "Perigo: crie uma zona de dano e ajuste raio e dano no inspetor. Teste a fase para observar o efeito no agente."
    Tool.SafeZone -> "Zona segura: posicione a área e ajuste seu raio no inspetor. A zona é uma entidade do cenário, separada do indivíduo neural."
    Tool.Key -> "Chave: posicione o item e defina um ID estável no inspetor. Use o mesmo ID nas condições Possui item de regras que dependam dessa chave."
    Tool.Door -> "Porta: posicione a porta e configure suas regras no painel Gatilhos e conexões. Ações de regra podem alterar o estado da entidade."
    Tool.Teleporter -> "Teletransporte: crie os pontos e vincule cada um ao ID do outro no inspetor. O vínculo deve ser recíproco; referências incompletas aparecem como aviso na hierarquia."
    Tool.Crate -> "Caixa: posicione e dimensione o objeto. Regras de cenário podem usar ações de carregar, soltar ou empurrar quando aplicáveis."
    Tool.MovingObstacle -> "Obstáculo móvel: posicione o bloco, abra Editar rota visualmente e marque pelo menos dois pontos. Ajuste velocidade e repetição no inspetor."
    Tool.Enemy -> "Inimigo: escolha patrulha, perseguição ou guarda no inspetor. Configure rota ou IDs de alvo exigidos pelo comportamento; raio e campo de visão podem ser ajustados visualmente."
    Tool.Erase -> "Borracha: toque em um bloco para removê-lo. Referências a entidades removidas são remapeadas quando possível e sinalizadas para correção quando o alvo deixa de existir."
}

@Composable
private fun GridCanvas(
    draft: EditorDraft, move: Boolean, tool: Tool, pathThickness: Double, selectedBlockIndices: List<Int>,
    selectedPoint: SelectedPoint?, selectedCells: Set<Cell>,
    routePreviewIndex: Int?, routePreview: List<Cell>,
    sensorPreviewIndex: Int?, sensorPreviewRange: Double, sensorPreviewFov: Double,
    zoomCommand: ZoomCommand?, onZoomHandled: () -> Unit,
    onTap: (Cell) -> Unit, onDragRect: (Cell, Cell) -> Unit,
    onDragContinuous: (Cell, Cell, Double, Double) -> Unit, onEraseCell: (Cell) -> Unit,
) {
    var viewport by remember { mutableStateOf(IntSize.Zero) }
    var scale by remember { mutableStateOf(1f) }
    var offset by remember { mutableStateOf(Offset.Zero) }
    var dragFrom by remember { mutableStateOf<Cell?>(null) }
    var dragTo by remember { mutableStateOf<Cell?>(null) }
    var dragPixels by remember { mutableStateOf(Offset.Zero) }
    val measurer = rememberTextMeasurer()

    val fitScale = if (viewport.width > 0 && viewport.height > 0) {
        min(viewport.width.toFloat() / draft.cols, viewport.height.toFloat() / draft.rows) * 0.98f
    } else 1f
    val minScale = fitScale * 0.5f
    val maxScale = max(120f, fitScale * 4f)

    fun fit() {
        scale = fitScale
        offset = Offset((viewport.width - draft.cols * fitScale) / 2f, (viewport.height - draft.rows * fitScale) / 2f)
    }

    fun zoomAround(center: Offset, factor: Float) {
        val next = (scale * factor).coerceIn(minScale, maxScale)
        val world = (center - offset) / scale
        offset = center - world * next
        scale = next
    }

    LaunchedEffect(viewport, draft.cols, draft.rows) { if (viewport.width > 0) fit() }
    LaunchedEffect(zoomCommand) {
        when (zoomCommand) {
            ZoomCommand.Fit -> fit()
            ZoomCommand.In -> zoomAround(Offset(viewport.width / 2f, viewport.height / 2f), 1.5f)
            ZoomCommand.Out -> zoomAround(Offset(viewport.width / 2f, viewport.height / 2f), 1f / 1.5f)
            null -> return@LaunchedEffect
        }
        onZoomHandled()
    }

    fun cellAt(point: Offset) = Cell(floor((point.x - offset.x) / scale).toInt(), floor((point.y - offset.y) / scale).toInt())

    val currentTap by rememberUpdatedState(onTap)
    val currentDragRect by rememberUpdatedState(onDragRect)
    val currentDragContinuous by rememberUpdatedState(onDragContinuous)
    val currentErase by rememberUpdatedState(onEraseCell)

    val surface = MaterialTheme.colorScheme.surfaceContainerLowest
    val gridLine = MaterialTheme.colorScheme.outlineVariant
    val border = MaterialTheme.colorScheme.outline
    val nlg = NlgTheme.colors
    val description = "Grade ${draft.cols} por ${draft.rows}. ${draft.blocks.size} blocos."

    Canvas(
        Modifier.fillMaxSize()
            .semantics { contentDescription = description }
            .onSizeChanged { viewport = it }
            .pointerInput(move) {
                if (move) detectTransformGestures { centroid, pan, zoom, _ ->
                    zoomAround(centroid, zoom)
                    offset += pan
                }
            }
            .pointerInput(move) {
                if (!move) detectTapGestures { currentTap(cellAt(it)) }
            }
            .pointerInput(move, tool) {
                if (!move) {
                    var lastErased: Cell? = null
                    detectDragGestures(
                        onDragStart = { point ->
                            val cell = cellAt(point)
                            dragFrom = cell; dragTo = cell; dragPixels = Offset.Zero; lastErased = null
                            if (tool == Tool.Erase) { currentErase(cell); lastErased = cell }
                        },
                        onDrag = { change, amount ->
                            dragPixels += amount
                            val cell = cellAt(change.position)
                            dragTo = cell
                            if (tool == Tool.Erase && cell != lastErased) { currentErase(cell); lastErased = cell }
                        },
                        onDragEnd = {
                            val from = dragFrom
                            val to = dragTo
                            if (from != null && to != null && tool != Tool.Erase) {
                                if (tool == Tool.Select || tool == Tool.Sensor) currentDragContinuous(
                                    from, to,
                                    (dragPixels.x / scale).toDouble(),
                                    (dragPixels.y / scale).toDouble(),
                                )
                                else currentDragRect(from, to)
                            }
                            dragFrom = null; dragTo = null; dragPixels = Offset.Zero
                        },
                        onDragCancel = { dragFrom = null; dragTo = null; dragPixels = Offset.Zero },
                    )
                }
            },
    ) {
        val gridSize = Size(draft.cols * scale, draft.rows * scale)
        drawRect(surface, topLeft = offset, size = gridSize)

        // Seleção de células é apenas uma camada de edição visual; não muda a fase.
        selectedCells.forEach { cell ->
            val topLeft = Offset(offset.x + cell.col * scale, offset.y + cell.row * scale)
            drawRect(Color(0x5535C6F4), topLeft, Size(scale, scale))
            drawRect(Color(0xFF35C6F4), topLeft, Size(scale, scale), style = Stroke(1.5f))
        }

        // Linhas: só onde cabem (espaçamento mínimo em pixels), sempre dentro da janela visível.
        val step = LineSteps.firstOrNull { it * scale >= MIN_LINE_SPACING_PX } ?: LineSteps.last()
        val top = max(offset.y, 0f)
        val bottom = min(offset.y + gridSize.height, size.height)
        val left = max(offset.x, 0f)
        val right = min(offset.x + gridSize.width, size.width)
        val firstCol = max(0, floor(-offset.x / scale).toInt())
        val lastCol = min(draft.cols, ceil((size.width - offset.x) / scale).toInt())
        val firstRow = max(0, floor(-offset.y / scale).toInt())
        val lastRow = min(draft.rows, ceil((size.height - offset.y) / scale).toInt())
        var col = ceil(firstCol / step.toFloat()).toInt() * step
        while (col <= lastCol) {
            val x = offset.x + col * scale
            drawLine(gridLine, Offset(x, top), Offset(x, bottom), strokeWidth = 1f)
            col += step
        }
        var row = ceil(firstRow / step.toFloat()).toInt() * step
        while (row <= lastRow) {
            val y = offset.y + row * scale
            drawLine(gridLine, Offset(left, y), Offset(right, y), strokeWidth = 1f)
            row += step
        }

        fun blockColor(type: BlockType): Color = when (type) {
            BlockType.Floor -> Color(0xFF39434F)
            BlockType.Path -> Color(0xFF596675)
            BlockType.Wall -> Color(0xFF7D8794)
            BlockType.Obstacle -> Color(0xFF8A6D4B)
            BlockType.Platform -> Color(0xFF647D83)
            BlockType.Trap -> Color(0xFFBD594E)
            BlockType.Hazard -> nlg.series[4]
            BlockType.SafeZone -> Color(0xFF438B70)
            BlockType.Key -> Color(0xFFD4B84C)
            BlockType.Door -> Color(0xFF9A8050)
            BlockType.Teleporter -> Color(0xFF8B68BD)
            BlockType.Crate -> Color(0xFF9A7656)
            BlockType.MovingObstacle -> Color(0xFFB18A4A)
            BlockType.Enemy -> Color(0xFFB84C54)
        }

        draft.blocks.forEachIndexed { index, block ->
            if (!draft.isVisible(block)) return@forEachIndexed
            val centerWidth = if (block.type == BlockType.Path) block.w else block.footprintWidth
            val centerHeight = if (block.type == BlockType.Path) block.h else block.footprintHeight
            val center = Offset(
                offset.x + (block.col + centerWidth / 2f + block.offsetX.toFloat()) * scale,
                offset.y + (block.row + centerHeight / 2f + block.offsetY.toFloat()) * scale,
            )
            val blockSize = Size(block.physicalWidth.toFloat() * scale, block.physicalHeight.toFloat() * scale)
            val topLeft = center - Offset(blockSize.width / 2f, blockSize.height / 2f)
            val bounds = if (block.type == BlockType.Path) {
                val angle = Math.toRadians(block.rotationDegrees)
                val halfX = (block.physicalWidth * abs(cos(angle)) + block.physicalHeight * abs(sin(angle))).toFloat() * scale / 2f
                val halfY = (block.physicalWidth * abs(sin(angle)) + block.physicalHeight * abs(cos(angle))).toFloat() * scale / 2f
                listOf(center.x - halfX, center.y - halfY, center.x + halfX, center.y + halfY)
            } else {
                val left = offset.x + block.col * scale
                val top = offset.y + block.row * scale
                listOf(left, top, left + block.footprintWidth * scale, top + block.footprintHeight * scale)
            }
            val boundsLeft = bounds[0]
            val boundsTop = bounds[1]
            val boundsRight = bounds[2]
            val boundsBottom = bounds[3]
            if (boundsLeft > size.width || boundsTop > size.height || boundsRight < 0f || boundsBottom < 0f) return@forEachIndexed
            if (block.type.circular) {
                val radius = block.radius.toFloat() * scale
                drawCircle(blockColor(block.type).copy(alpha = 0.6f), radius, center)
                drawCircle(blockColor(block.type), radius, center, style = Stroke(2f))
            } else {
                val surfaceColor = parseEditorColor(block.colorOverride, blockColor(block.type))
                rotate(block.rotationDegrees.toFloat(), pivot = center) {
                    drawRect(surfaceColor, topLeft, blockSize)
                    if (scale >= 6f) drawRect(Color.Black.copy(alpha = 0.35f), topLeft, blockSize, style = Stroke(1f))
                    if (index in selectedBlockIndices) {
                        drawRect(Color(0xFF35C6F4), topLeft, blockSize, style = Stroke(3f))
                    }
                }
            }
            if ((block.type == BlockType.MovingObstacle || block.type == BlockType.Enemy) && block.route.isNotEmpty()) {
                val routePoints = block.route.map { point ->
                    Offset(offset.x + (point.col + 0.5f) * scale, offset.y + (point.row + 0.5f) * scale)
                }
                routePoints.zipWithNext().forEach { (from, to) ->
                    drawLine(if (block.type == BlockType.Enemy) Color(0xFFFF8C8C) else Color(0xFFFFD166), from, to, strokeWidth = max(2f, scale * 0.035f))
                }
                if (block.loop && routePoints.size > 2) {
                    drawLine(if (block.type == BlockType.Enemy) Color(0xFFFF8C8C) else Color(0xFFFFD166), routePoints.last(), routePoints.first(), strokeWidth = max(2f, scale * 0.035f))
                }
                routePoints.forEachIndexed { routeIndex, point ->
                    drawCircle(if (routeIndex == 0) Color(0xFF35C6F4) else if (block.type == BlockType.Enemy) Color(0xFFFF8C8C) else Color(0xFFFFD166), max(3f, scale * 0.12f), point)
                }
            }
            if (block.type.circular && index in selectedBlockIndices) {
                drawCircle(Color(0xFF35C6F4), radius = block.radius.toFloat() * scale,
                    center = center, style = Stroke(3f))
            }
        }

        // Pré-visualização do retângulo sendo arrastado.
        val previewFrom = dragFrom
        val previewTo = dragTo
        val previewType = tool.blockType()
        if (previewFrom != null && previewTo != null && previewType != null) {
            val c0 = min(previewFrom.col, previewTo.col).coerceIn(0, draft.cols - 1)
            val c1 = max(previewFrom.col, previewTo.col).coerceIn(0, draft.cols - 1)
            val r0 = min(previewFrom.row, previewTo.row).coerceIn(0, draft.rows - 1)
            val r1 = max(previewFrom.row, previewTo.row).coerceIn(0, draft.rows - 1)
            val topLeft = Offset(offset.x + c0 * scale, offset.y + r0 * scale)
            val previewWidth = c1 - c0 + 1
            val previewHeight = r1 - r0 + 1
            val previewSize = if (previewType == BlockType.Path) {
                if (previewWidth >= previewHeight) Size(previewWidth * scale, pathThickness.toFloat() * scale)
                else Size(pathThickness.toFloat() * scale, previewHeight * scale)
            } else Size(previewWidth * scale, previewHeight * scale)
            val previewCenter = topLeft + Offset(previewWidth * scale / 2f, previewHeight * scale / 2f)
            val previewTopLeft = previewCenter - Offset(previewSize.width / 2f, previewSize.height / 2f)
            if (previewType.circular) {
                val previewBlock = GridBlock(previewType, c0, r0, previewWidth, previewHeight)
                drawCircle(blockColor(previewType).copy(alpha = 0.45f), previewBlock.radius.toFloat() * scale, previewCenter)
                drawCircle(border, previewBlock.radius.toFloat() * scale, previewCenter, style = Stroke(3f))
            } else {
                drawRect(blockColor(previewType).copy(alpha = 0.45f), previewTopLeft, previewSize)
                drawRect(border, previewTopLeft, previewSize, style = Stroke(3f))
            }
            val label = measurer.measure("${previewWidth}×${previewHeight}", TextStyle(color = Color.White, fontSize = 13.sp, fontWeight = FontWeight.Bold))
            drawRect(Color.Black.copy(alpha = 0.6f), topLeft, Size(label.size.width + 12f, label.size.height + 6f))
            drawText(label, topLeft = topLeft + Offset(6f, 3f))
        }

        fun marker(cell: Cell?, color: Color, letter: String, selected: Boolean) {
            if (cell == null) return
            val center = Offset(offset.x + (cell.col + 0.5f) * scale, offset.y + (cell.row + 0.5f) * scale)
            val radius = max(scale * 0.42f, 11f)
            if (selected) drawCircle(Color(0xFF35C6F4), radius + 5f, center, style = Stroke(3f))
            drawCircle(color, radius, center)
            drawCircle(Color.White, radius, center, style = Stroke(2.5f))
            val glyph = measurer.measure(letter, TextStyle(color = Color.White, fontSize = 13.sp, fontWeight = FontWeight.Bold))
            drawText(glyph, topLeft = center - Offset(glyph.size.width / 2f, glyph.size.height / 2f))
        }
        val eventConnections = buildSet {
            draft.blocks.forEachIndexed { sourceIndex, source ->
                source.rules.flatMap { it.actions }
                    .filter { it.type == "emit_event" && !it.eventName.isNullOrBlank() }
                    .forEach { action ->
                        val eventName = action.eventName
                        draft.blocks.forEachIndexed { targetIndex, target ->
                            val receives = target.rules.any { rule ->
                                rule.condition.type == "event" &&
                                    rule.condition.eventName == eventName &&
                                    (rule.condition.sourceEntityId == null ||
                                        rule.condition.sourceEntityId == "block-${(sourceIndex + 1).toString().padStart(4, '0')}")
                            }
                            if (receives && (
                                    selectedBlockIndices.isEmpty() ||
                                        sourceIndex in selectedBlockIndices ||
                                        targetIndex in selectedBlockIndices
                                )
                            ) add(sourceIndex to targetIndex)
                        }
                    }
            }
        }
        eventConnections.forEach { (sourceIndex, targetIndex) ->
            val source = draft.blocks[sourceIndex]
            val target = draft.blocks[targetIndex]
            val from = Offset(
                offset.x + (source.col + source.footprintWidth / 2.0 + source.offsetX).toFloat() * scale,
                offset.y + (source.row + source.footprintHeight / 2.0 + source.offsetY).toFloat() * scale,
            )
            val to = Offset(
                offset.x + (target.col + target.footprintWidth / 2.0 + target.offsetX).toFloat() * scale,
                offset.y + (target.row + target.footprintHeight / 2.0 + target.offsetY).toFloat() * scale,
            )
            val connectionColor = Color(0xFFB388FF)
            drawLine(
                connectionColor,
                from,
                to,
                strokeWidth = max(2f, scale * 0.045f),
                pathEffect = androidx.compose.ui.graphics.PathEffect.dashPathEffect(floatArrayOf(8f, 6f)),
            )
            drawCircle(connectionColor, radius = max(3f, scale * 0.09f), center = from)
            drawCircle(connectionColor, radius = max(3f, scale * 0.09f), center = to)
        }
        if (routePreviewIndex != null && routePreview.isNotEmpty()) {
            val routeType = draft.blocks.getOrNull(routePreviewIndex)?.type
            val routeColor = if (routeType == BlockType.Enemy) Color(0xFFFF8C8C) else Color(0xFF35C6F4)
            val points = routePreview.map { point ->
                Offset(offset.x + (point.col + 0.5f) * scale, offset.y + (point.row + 0.5f) * scale)
            }
            points.zipWithNext().forEach { (from, to) ->
                drawLine(routeColor, from, to, strokeWidth = max(3f, scale * 0.055f))
            }
            points.forEachIndexed { index, point ->
                drawCircle(
                    if (index == 0) Color(0xFF64C56A) else routeColor,
                    radius = max(4f, scale * 0.14f),
                    center = point,
                )
                drawCircle(
                    Color.White,
                    radius = max(1.5f, scale * 0.045f),
                    center = point,
                )
            }
        }
        if (sensorPreviewIndex != null) {
            val sensor = draft.blocks.getOrNull(sensorPreviewIndex)
            if (sensor?.type == BlockType.Enemy && sensorPreviewRange.isFinite()) {
                val center = Offset(
                    offset.x + (sensor.col + sensor.footprintWidth / 2.0 + sensor.offsetX).toFloat() * scale,
                    offset.y + (sensor.row + sensor.footprintHeight / 2.0 + sensor.offsetY).toFloat() * scale,
                )
                val radius = sensorPreviewRange.coerceAtLeast(0.5).toFloat() * scale
                val sensorColor = Color(0xFF35C6F4)
                val bounds = androidx.compose.ui.geometry.Size(radius * 2f, radius * 2f)
                val topLeft = Offset(center.x - radius, center.y - radius)
                val fov = sensorPreviewFov.coerceIn(1.0, 360.0).toFloat()
                val startAngle = sensor.rotationDegrees.toFloat() - fov / 2f
                drawCircle(sensorColor.copy(alpha = 0.08f), radius = radius, center = center)
                drawArc(
                    color = sensorColor.copy(alpha = 0.18f),
                    startAngle = startAngle,
                    sweepAngle = fov,
                    useCenter = true,
                    topLeft = topLeft,
                    size = bounds,
                )
                drawCircle(sensorColor.copy(alpha = 0.8f), radius = radius, center = center, style = Stroke(2f))
                drawArc(
                    color = sensorColor,
                    startAngle = startAngle,
                    sweepAngle = fov,
                    useCenter = false,
                    topLeft = topLeft,
                    size = bounds,
                    style = Stroke(2f),
                )
                listOf(startAngle, startAngle + fov).forEach { degrees ->
                    val radians = Math.toRadians(degrees.toDouble())
                    val end = Offset(
                        center.x + kotlin.math.cos(radians).toFloat() * radius,
                        center.y + kotlin.math.sin(radians).toFloat() * radius,
                    )
                    drawLine(sensorColor, center, end, strokeWidth = 2f)
                }
                drawCircle(Color.White, radius = max(3f, scale * 0.08f), center = center)
            }
        }
        if (draft.layers.firstOrNull { it.id == "default" }?.visible != false) {
            marker(draft.start, nlg.info, "A", selectedPoint == SelectedPoint.Start)
            marker(draft.goal, nlg.success, "B", selectedPoint == SelectedPoint.Goal)
        }

        drawRect(border, offset, gridSize, style = Stroke(2f))
    }
}

@file:OptIn(androidx.compose.foundation.layout.ExperimentalLayoutApi::class)

package com.neurallinkgame.app.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.neurallinkgame.app.PhaseEntityView
import com.neurallinkgame.app.PhaseEntry
import com.neurallinkgame.app.PhaseIssue
import com.neurallinkgame.app.PhasePreview

@Composable
fun PhasesScreen(
    phases: List<PhaseEntry>, loading: Boolean, opening: String?, preview: PhasePreview?, issues: List<PhaseIssue>,
    onOpen: (String) -> Unit, onClose: () -> Unit, onRefresh: () -> Unit, onNew: () -> Unit,
    onEdit: (String) -> Unit,
) {
    if (preview != null) {
        BackHandler(onBack = onClose)
        PhaseDetail(preview, issues, onClose, onEdit)
        return
    }
    var query by rememberSaveable { mutableStateOf("") }
    val filtered = remember(phases, query) {
        val text = query.trim()
        if (text.isEmpty()) phases
        else phases.filter { it.name.contains(text, ignoreCase = true) || it.phaseId.contains(text, ignoreCase = true) }
    }
    val invalidCount = phases.count { !it.valid }
    ScreenContainer {
        LazyColumn(
            Modifier.fillMaxSize(), contentPadding = androidx.compose.foundation.layout.PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            item {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        Text("Fases", style = MaterialTheme.typography.headlineSmall)
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            OutlinedButton(onClick = onRefresh, enabled = !loading) { Text(if (loading) "Atualizando…" else "Atualizar") }
                            Button(onClick = onNew) { Text("Nova fase") }
                        }
                    }
                    if (loading) LinearProgressIndicator(Modifier.fillMaxWidth())
                    if (phases.isNotEmpty()) {
                        Text(
                            "${phases.size} fases" + if (invalidCount > 0) " · $invalidCount inválidas" else "",
                            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        OutlinedTextField(
                            value = query, onValueChange = { query = it }, singleLine = true,
                            label = { Text("Buscar por nome ou identificador") }, modifier = Modifier.fillMaxWidth(),
                        )
                    }
                }
            }
            if (!loading && phases.isEmpty()) {
                item {
                    EmptyState(
                        "Nenhuma fase no projeto",
                        "Toque em “Nova fase” para desenhar uma grade com ponto de partida (A) e chegada (B).",
                    )
                }
            } else if (phases.isNotEmpty() && filtered.isEmpty()) {
                item { EmptyState("Nada encontrado", "Nenhuma fase corresponde a “${query.trim()}”.") }
            }
            items(filtered, key = { it.phaseId }) { phase -> PhaseCard(phase, opening == phase.phaseId, onOpen) }
        }
    }
}

@Composable
private fun PhaseCard(phase: PhaseEntry, opening: Boolean, onOpen: (String) -> Unit) {
    val container = if (phase.valid) MaterialTheme.colorScheme.surfaceContainerHigh else MaterialTheme.colorScheme.errorContainer
    Card(
        Modifier.fillMaxWidth().clickable(enabled = phase.valid && !opening, onClickLabel = "Abrir fase") { onOpen(phase.phaseId) },
        colors = CardDefaults.cardColors(containerColor = container),
    ) {
        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Text(phase.name, style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                if (!phase.valid) StatusPill("Inválida", MaterialTheme.colorScheme.error)
            }
            Text(phase.phaseId, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                StatusPill("rev ${phase.revision}", MaterialTheme.colorScheme.secondary)
                StatusPill("${phase.entityCount} entidades", MaterialTheme.colorScheme.secondary)
                StatusPill("${phase.objectiveCount} objetivos", MaterialTheme.colorScheme.secondary)
            }
            if (!phase.valid) {
                Text(
                    "Não pode ser aberta: ${phase.error ?: "sem detalhe"}",
                    color = MaterialTheme.colorScheme.onErrorContainer, style = MaterialTheme.typography.bodySmall,
                )
            }
            if (opening) LinearProgressIndicator(Modifier.fillMaxWidth())
        }
    }
}

private fun severityLabel(severity: String): String = when {
    severity.contains("error", ignoreCase = true) -> "Erro"
    severity.contains("warn", ignoreCase = true) -> "Aviso"
    else -> severity.replaceFirstChar { it.uppercase() }
}

@Composable
private fun PhaseDetail(
    preview: PhasePreview, issues: List<PhaseIssue>, onClose: () -> Unit, onEdit: (String) -> Unit,
) {
    var selectedId by rememberSaveable(preview.phaseId) { mutableStateOf<String?>(null) }
    val palette = NlgTheme.colors.series
    val types = remember(preview) { preview.entities.map { it.type }.distinct().sorted() }
    val colors = remember(preview, palette) { preview.entities.map { entityColor(it, types, palette) } }
    val selected = preview.entities.withIndex().firstOrNull { it.value.id == selectedId }
    ScreenContainer {
        LazyColumn(
            Modifier.fillMaxSize(), contentPadding = androidx.compose.foundation.layout.PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            item {
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        TextButton(onClick = onClose) { Text("← Voltar às fases") }
                        if (preview.editableInGrid) {
                            Button(onClick = { onEdit(preview.phaseId) }) { Text("Editar grade") }
                        }
                    }
                    Text(preview.name, style = MaterialTheme.typography.headlineSmall)
                    Text(
                        "${preview.phaseId} · rev ${preview.revision} · %.0f × %.0f".format(preview.worldWidth, preview.worldHeight),
                        style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
            item {
                PhaseCanvas(preview, colors, selected?.index) { index -> selectedId = index?.let { preview.entities[it].id } }
                Text(
                    "Toque em uma entidade para ver os detalhes. Pré-visualização somente leitura.",
                    style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(top = 4.dp),
                )
            }
            if (selected != null) {
                item {
                    val entity = selected.value
                    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.primaryContainer)) {
                        Column(Modifier.padding(12.dp).fillMaxWidth()) {
                            Text(entity.id, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onPrimaryContainer)
                            Text(
                                "${entity.type} · x %.1f · y %.1f".format(entity.x, entity.y),
                                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onPrimaryContainer,
                            )
                        }
                    }
                }
            }
            item {
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("Validação", style = MaterialTheme.typography.titleSmall)
                    if (issues.isEmpty()) {
                        StatusPill("Sem problemas", NlgTheme.colors.success)
                    } else {
                        issues.forEach {
                            val color = if (it.severity.contains("warn", ignoreCase = true)) NlgTheme.colors.warning else MaterialTheme.colorScheme.error
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.Top) {
                                StatusPill(severityLabel(it.severity), color)
                                Text(it.message, style = MaterialTheme.typography.bodySmall, modifier = Modifier.weight(1f))
                            }
                        }
                    }
                }
            }
            item {
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("Tipos de entidade", style = MaterialTheme.typography.titleSmall)
                    types.forEach { type ->
                        val first = preview.entities.indexOfFirst { it.type == type }
                        LegendItem(colors[first], "$type · ${preview.entities.count { it.type == type }}")
                    }
                    Text("Entidades (${preview.entities.size})", style = MaterialTheme.typography.titleSmall, modifier = Modifier.padding(top = 8.dp))
                }
            }
            items(preview.entities.size) { index ->
                val entity = preview.entities[index]
                val isSelected = entity.id == selectedId
                Row(
                    Modifier.fillMaxWidth()
                        .background(
                            if (isSelected) MaterialTheme.colorScheme.primaryContainer else Color.Transparent,
                            RoundedCornerShape(8.dp),
                        )
                        .clickable(onClickLabel = "Destacar no mapa") { selectedId = if (isSelected) null else entity.id }
                        .semantics(mergeDescendants = true) { this.selected = isSelected }
                        .padding(horizontal = 8.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    ColorDot(colors[index])
                    Text(entity.id, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.weight(1f))
                    Text(entity.type, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}

/** Cor declarada pela fase, quando válida; senão a cor da paleta atribuída ao tipo. */
private fun entityColor(entity: PhaseEntityView, types: List<String>, palette: List<Color>): Color {
    val declared = entity.color?.let { runCatching { Color(android.graphics.Color.parseColor(it)) }.getOrNull() }
    return declared ?: palette[types.indexOf(entity.type).coerceAtLeast(0) % palette.size]
}

/** Área da fase com grade e entidades; toque seleciona a entidade mais próxima (ou limpa a seleção). */
@Composable
private fun PhaseCanvas(
    preview: PhasePreview, colors: List<Color>, selectedIndex: Int?, onSelect: (Int?) -> Unit,
) {
    val border = MaterialTheme.colorScheme.outline
    val grid = MaterialTheme.colorScheme.outlineVariant
    val ring = MaterialTheme.colorScheme.onSurface
    val ratio = (preview.worldWidth / preview.worldHeight).coerceIn(0.25f, 4f)
    val description = "Mapa da fase ${preview.name} com ${preview.entities.size} entidades."
    Canvas(
        Modifier.fillMaxWidth().aspectRatio(ratio)
            .background(MaterialTheme.colorScheme.surfaceContainerLowest)
            .semantics { contentDescription = description }
            .pointerInput(preview) {
                detectTapGestures { tap ->
                    val limit = 36.dp.toPx()
                    var best: Int? = null
                    var bestDistance = limit
                    preview.entities.forEachIndexed { index, entity ->
                        val x = entity.x / preview.worldWidth * size.width
                        val y = size.height - entity.y / preview.worldHeight * size.height
                        val distance = (Offset(x, y) - tap).getDistance()
                        if (distance <= bestDistance) { best = index; bestDistance = distance }
                    }
                    onSelect(best)
                }
            },
    ) {
        val divisions = 10
        for (i in 1 until divisions) {
            val x = size.width * i / divisions
            val y = size.height * i / divisions
            drawLine(grid, Offset(x, 0f), Offset(x, size.height), strokeWidth = 1f)
            drawLine(grid, Offset(0f, y), Offset(size.width, y), strokeWidth = 1f)
        }
        drawRect(border, style = Stroke(width = 2f))
        val radius = (minOf(size.width, size.height) / 60f).coerceIn(6f, 14f)
        preview.entities.forEachIndexed { index, entity ->
            val center = Offset(entity.x / preview.worldWidth * size.width, size.height - entity.y / preview.worldHeight * size.height)
            drawCircle(colors[index], radius = radius, center = center)
            drawCircle(ring.copy(alpha = 0.5f), radius = radius, center = center, style = Stroke(width = 1.5f))
            if (index == selectedIndex) drawCircle(ring, radius = radius * 2f, center = center, style = Stroke(width = 4f))
        }
    }
}

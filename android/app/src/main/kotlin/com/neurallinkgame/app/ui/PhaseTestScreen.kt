@file:OptIn(androidx.compose.foundation.layout.ExperimentalLayoutApi::class)

package com.neurallinkgame.app.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.unit.dp
import com.neurallinkgame.app.PhaseTestEntity
import com.neurallinkgame.app.PhaseTestUi
import kotlin.math.ceil

@Composable
fun PhaseTestScreen(
    ui: PhaseTestUi,
    playing: Boolean,
    loading: Boolean,
    onBack: () -> Unit,
    onTogglePlay: () -> Unit,
    onStep: () -> Unit,
    onRestart: () -> Unit,
    onMove: (Double, Double) -> Unit,
    onInspect: (String) -> Unit,
) {
    BackHandler(onBack = onBack)
    val selected = ui.selectedEntity
    ScreenContainer {
        LazyColumn(
            Modifier.fillMaxSize(),
            contentPadding = PaddingValues(14.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            item {
                Row(
                    Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Column(Modifier.weight(1f)) {
                        Text("Teste da fase", style = MaterialTheme.typography.headlineSmall)
                        Text(
                            "${ui.phaseId} · rev ${ui.revision} · tick ${ui.tick}",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    TextButton(onClick = onBack) { Text("← Editor") }
                }
            }
            item {
                FlowRow(
                    Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalArrangement = Arrangement.spacedBy(4.dp),
                ) {
                    PlaytestPill(
                        when (ui.phaseState) {
                            "won" -> "Concluída"
                            "failed" -> "Falhou"
                            else -> "Em teste"
                        },
                        when (ui.phaseState) {
                            "won" -> Color(0xFF4CAF50)
                            "failed" -> MaterialTheme.colorScheme.error
                            else -> MaterialTheme.colorScheme.primary
                        },
                    )
                    OutlinedButton(onClick = onStep, enabled = !playing && !loading) { Text("＋ 1 tick") }
                    Button(onClick = onTogglePlay, enabled = !loading && ui.phaseState == "running") {
                        Text(if (playing) "Pausar" else "Executar")
                    }
                    TextButton(onClick = onRestart, enabled = !loading) { Text("Reiniciar") }
                }
                if (loading) LinearProgressIndicator(Modifier.fillMaxWidth().padding(top = 6.dp))
            }
            item {
                PlaytestCanvas(ui, selected?.id)
            }
            item {
                Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainerHigh)) {
                    Column(
                        Modifier.fillMaxWidth().padding(12.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        Text("Controle manual", style = MaterialTheme.typography.titleSmall)
                        Text(
                            "Use os controles para deslocar o agente em passos de 0,25 unidade. A física e os objetivos são atualizados a cada movimento.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.Center) {
                            OutlinedButton(onClick = { onMove(0.0, 0.25) }, enabled = !playing && !loading) {
                                Text("↑")
                            }
                        }
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.Center) {
                            OutlinedButton(onClick = { onMove(-0.25, 0.0) }, enabled = !playing && !loading) { Text("←") }
                            Spacer(Modifier.width(12.dp))
                            OutlinedButton(onClick = { onMove(0.25, 0.0) }, enabled = !playing && !loading) { Text("→") }
                        }
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.Center) {
                            OutlinedButton(onClick = { onMove(0.0, -0.25) }, enabled = !playing && !loading) {
                                Text("↓")
                            }
                        }
                    }
                }
            }
            item {
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("Inspecionar entidades", style = MaterialTheme.typography.titleSmall)
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        items(ui.entities, key = { it.id }) { entity ->
                            OutlinedButton(
                                onClick = { onInspect(entity.id) },
                                enabled = !loading,
                            ) { Text(entity.id, maxLines = 1) }
                        }
                    }
                    if (selected != null) {
                        EntityInspectionCard(selected)
                    } else {
                        Text(
                            "Selecione uma entidade para inspecionar posição, estado e componentes.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }
            if (ui.objectives.isNotEmpty()) {
                item {
                    Column(verticalArrangement = Arrangement.spacedBy(5.dp)) {
                        Text("Objetivos", style = MaterialTheme.typography.titleSmall)
                        ui.objectives.forEach { (id, status) ->
                            Row(
                                Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                            ) {
                                Text(id, style = MaterialTheme.typography.bodySmall)
                                Text(status, style = MaterialTheme.typography.labelMedium)
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun PlaytestPill(label: String, color: Color) {
    Surface(color = color.copy(alpha = 0.14f), shape = RoundedCornerShape(50)) {
        Text(
            label,
            modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp),
            color = color,
            style = MaterialTheme.typography.labelMedium,
        )
    }
}

@Composable
private fun EntityInspectionCard(entity: PhaseTestEntity) {
    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.primaryContainer)) {
        Column(Modifier.fillMaxWidth().padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(entity.id, style = MaterialTheme.typography.titleSmall)
            Text(
                "${entity.type} · x %.2f · y %.2f".format(entity.x, entity.y),
                style = MaterialTheme.typography.bodySmall,
            )
            Text(
                "Ativa: ${entity.enabled} · estado: ${entity.state ?: "sem estado de cenário"}",
                style = MaterialTheme.typography.bodySmall,
            )
            Text(
                "Componentes: ${entity.components.joinToString().ifBlank { "nenhum" }}",
                style = MaterialTheme.typography.bodySmall,
            )
        }
    }
}

@Composable
private fun PlaytestCanvas(ui: PhaseTestUi, selectedId: String?) {
    val background = MaterialTheme.colorScheme.surfaceContainerLow
    val gridColor = MaterialTheme.colorScheme.outlineVariant
    Box(
        Modifier.fillMaxWidth().height(260.dp).clip(RoundedCornerShape(12.dp))
            .background(background).border(1.dp, gridColor, RoundedCornerShape(12.dp)),
    ) {
        Canvas(Modifier.fillMaxSize().padding(8.dp)) {
            val worldWidth = ui.worldWidth.coerceAtLeast(1.0)
            val worldHeight = ui.worldHeight.coerceAtLeast(1.0)
            val camera = WorldCamera2D.fit(
                size.width, size.height, worldWidth.toFloat(), worldHeight.toFloat(),
            )
            val stepX = if (worldWidth > 40.0) ceil(worldWidth / 40.0).toInt() else 1
            val stepY = if (worldHeight > 40.0) ceil(worldHeight / 40.0).toInt() else 1
            var x = 0
            while (x <= worldWidth.toInt()) {
                val top = camera.worldToScreen(x.toFloat(), worldHeight.toFloat())
                val bottom = camera.worldToScreen(x.toFloat(), 0f)
                drawLine(gridColor, top, bottom, strokeWidth = 1f)
                x += stepX
            }
            var y = 0
            while (y <= worldHeight.toInt()) {
                val left = camera.worldToScreen(0f, y.toFloat())
                val right = camera.worldToScreen(worldWidth.toFloat(), y.toFloat())
                drawLine(gridColor, left, right, strokeWidth = 1f)
                y += stepY
            }
            ui.entities.forEach { entity ->
                val center = camera.worldToScreen(entity.x.toFloat(), entity.y.toFloat())
                val color = when {
                    entity.id == ui.agentEntityId -> Color(0xFF22A99A)
                    entity.type == "start" -> Color(0xFFDBA83C)
                    entity.type == "goal" -> Color(0xFF58B86B)
                    entity.type.contains("enemy") -> Color(0xFFE36A6A)
                    entity.type in setOf("wall", "obstacle", "platform", "crate", "door") -> Color(0xFF788493)
                    entity.type in setOf("trap", "damage_zone") -> Color(0xFFE08C45)
                    else -> Color(0xFF7E9CC8)
                }
                if (entity.width != null && entity.height != null) {
                    val width = camera.worldLength(entity.width.toFloat())
                    val height = camera.worldLength(entity.height.toFloat())
                    drawRect(
                        color,
                        topLeft = Offset(center.x - width / 2f, center.y - height / 2f),
                        size = Size(width, height),
                    )
                } else {
                    val radius = camera.worldLength((entity.radius ?: 0.25).toFloat())
                    drawCircle(color, radius = radius, center = center)
                }
                if (entity.id == selectedId) {
                    val radius = camera.worldLength((entity.radius ?: 0.45).toFloat()) + 5f
                    drawCircle(Color.White, radius = radius, center = center, style = Stroke(2.5f))
                }
            }
        }
    }
}

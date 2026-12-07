@file:OptIn(androidx.compose.foundation.layout.ExperimentalLayoutApi::class)

package com.neurallinkgame.app.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.runtime.key
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.neurallinkgame.app.ChatEntry
import com.neurallinkgame.app.CycleSummary
import com.neurallinkgame.app.LiveMember
import com.neurallinkgame.app.LiveSpeed
import com.neurallinkgame.app.LiveUi
import com.neurallinkgame.app.LiveWorld
import com.neurallinkgame.app.PhaseEntityView

/** Cor de cada indivíduo (a mesma no mapa, na lista e no chat); o número também aparece em texto. */
private fun memberColors(count: Int): List<Color> =
    List(count.coerceAtLeast(1)) { Color.hsv((it * 360f / count.coerceAtLeast(1)) % 360f, 0.6f, 0.95f) }

private fun statusLabel(status: String): String = when (status) {
    "running" -> "andando"
    "success" -> "chegou"
    "failure" -> "falhou"
    "timeout" -> "tempo esgotado"
    "dead" -> "morto"
    "eliminated" -> "eliminado"
    else -> status
}

/**
 * Tela principal da execução: mapa com os indivíduos andando (rodada a rodada), o que já foi
 * pisado e encontrado, e o chat dos agentes só com o que importa.
 */
@Composable
fun LiveScreen(
    ui: LiveUi,
    onBack: () -> Unit, onTogglePlay: () -> Unit, onStep: () -> Unit,
    onSpeed: (LiveSpeed) -> Unit, onToggleAll: () -> Unit, onToggleExplored: () -> Unit,
    onDiscard: () -> Unit, onToggleAuto: () -> Unit,
) {
    BackHandler(onBack = onBack)
    val colors = remember(ui.members.size) { memberColors(ui.members.size) }
    val world = ui.world
    ScreenContainer {
        Column(Modifier.fillMaxSize().padding(horizontal = 12.dp, vertical = 8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
                TextButton(onClick = onBack) { Text("← Experimentos") }
                Text(
                    "Geração ${ui.generation} · rodada ${ui.tick}",
                    style = MaterialTheme.typography.titleSmall,
                )
            }
            if (world == null) {
                LinearProgressIndicator(Modifier.fillMaxWidth())
                Text("Carregando o mapa…", style = MaterialTheme.typography.bodyMedium)
                return@Column
            }
            Summary(ui, world)
            LiveMap(ui, world, colors)
            Controls(ui, onTogglePlay, onStep, onSpeed, onToggleAll, onToggleExplored, onToggleAuto)
            ui.finishedCycle?.let { FinishedCard(it, ui.members, onTogglePlay, onDiscard) }
            MemberRow(ui.members, colors)
            ChatPanel(ui.chat, ui.members, colors, Modifier.weight(1f))
        }
    }
}

@Composable
private fun Summary(ui: LiveUi, world: LiveWorld) {
    val arrived = ui.members.count { it.status == "success" }
    val out = ui.members.count { it.status != "running" && it.status != "success" }
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        StatTile("andando", ui.totals.active.toString(), Modifier.weight(1f))
        StatTile("chegaram", arrived.toString(), Modifier.weight(1f))
        StatTile("fora", out.toString(), Modifier.weight(1f))
        StatTile("células novas", ui.totals.newCells.toString(), Modifier.weight(1f))
        StatTile("exploradas", world.visits.size.toString(), Modifier.weight(1f))
    }
}

private fun entityColor(entity: PhaseEntityView, fallback: Color): Color {
    entity.color?.let { declared ->
        runCatching { Color(android.graphics.Color.parseColor(declared)) }.getOrNull()?.let { return it }
    }
    return when (entity.type) {
        "wall" -> Color(0xFF7D8794)
        "obstacle" -> Color(0xFF8A6D4B)
        "damage_zone" -> Color(0xFFA94343)
        "goal" -> Color(0xFF46C2A5)
        "start" -> Color(0xFF4D9DE0)
        else -> fallback
    }
}

/**
 * Mapa ao vivo. Posições dos indivíduos são interpoladas apenas na apresentação, sem alterar o estado lógico.
 * Fundo: quadrados já pisados (mais escuros = mais passagens). Por cima: entidades
 * encontradas (ou todas, com a chave "mapa completo"), trilha de cada indivíduo e o indivíduo.
 */
@Composable
private fun LiveMap(ui: LiveUi, world: LiveWorld, memberColors: List<Color>) {
    val preview = world.preview
    val background = MaterialTheme.colorScheme.surfaceContainerLowest
    val border = MaterialTheme.colorScheme.outline
    val grid = MaterialTheme.colorScheme.outlineVariant
    val walked = MaterialTheme.colorScheme.primary
    val fallback = MaterialTheme.colorScheme.secondary
    val ring = MaterialTheme.colorScheme.onSurface
    val ratio = (preview.worldWidth / preview.worldHeight).coerceIn(0.5f, 2f)
    // Interpolação exclusivamente visual: os alvos continuam sendo os estados exatos do núcleo.
    // O tempo acompanha a cadência do modo selecionado, com um piso para evitar saltos curtos.
    val animationDurationMs = when (ui.speed) {
        LiveSpeed.Slow -> 450
        LiveSpeed.Normal -> 120
        LiveSpeed.Fast, LiveSpeed.Turbo -> 80
    }
    val animatedMembers = ui.members.map { member ->
        key(member.id) {
            val animatedX = animateFloatAsState(
                targetValue = member.x,
                animationSpec = tween(durationMillis = animationDurationMs, easing = LinearEasing),
            ).value
            val animatedY = animateFloatAsState(
                targetValue = member.y,
                animationSpec = tween(durationMillis = animationDurationMs, easing = LinearEasing),
            ).value
            member.copy(x = animatedX, y = animatedY)
        }
    }
    val labelPaint = remember {
        android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
            textAlign = android.graphics.Paint.Align.CENTER
            isFakeBoldText = true
            color = android.graphics.Color.BLACK
        }
    }
    val description = "Mapa ao vivo: ${ui.members.size} indivíduos, rodada ${ui.tick}, ${world.visits.size} células exploradas, ${world.revealed.size} entidades encontradas."
    Canvas(
        Modifier.fillMaxWidth().aspectRatio(ratio).background(background, RoundedCornerShape(8.dp))
            .semantics { contentDescription = description },
    ) {
        @Suppress("UNUSED_VARIABLE") val redraw = ui.version // lê o contador para redesenhar a cada quadro
        val camera = WorldCamera2D.fit(
            size.width, size.height, preview.worldWidth, preview.worldHeight,
        )
        val sx = camera.scale
        val sy = camera.scale
        fun px(x: Float) = camera.worldToScreen(x, 0f).x
        fun py(y: Float) = camera.worldToScreen(0f, y).y

        val divisions = 10
        for (i in 1 until divisions) {
            val worldX = preview.worldWidth * i / divisions
            val worldY = preview.worldHeight * i / divisions
            val verticalTop = camera.worldToScreen(worldX, preview.worldHeight)
            val verticalBottom = camera.worldToScreen(worldX, 0f)
            val horizontalLeft = camera.worldToScreen(0f, worldY)
            val horizontalRight = camera.worldToScreen(preview.worldWidth, worldY)
            drawLine(grid, verticalTop, verticalBottom, strokeWidth = 1f)
            drawLine(grid, horizontalLeft, horizontalRight, strokeWidth = 1f)
        }
        // Quadrados já pisados.
        val cellSize = Size(sx, sy)
        if (ui.showExplored) {
            world.visits.forEach { (key, count) ->
                val col = LiveWorld.cellColumn(key)
                val row = LiveWorld.cellRow(key)
                val alpha = (0.18f + 0.1f * count).coerceAtMost(0.6f)
                drawRect(walked.copy(alpha = alpha), camera.worldToScreen(col.toFloat(), (row + 1).toFloat()), cellSize)
            }
        }
        // Entidades encontradas.
        val radius = (minOf(sx, sy) * 0.5f).coerceIn(3.dp.toPx(), 9.dp.toPx())
        preview.entities.forEachIndexed { index, entity ->
            if (!ui.showAll && index !in world.revealed) return@forEachIndexed
            val color = entityColor(entity, fallback)
            val alpha = if (index in world.revealed) 1f else 0.35f
            drawCircle(color.copy(alpha = alpha), radius, Offset(px(entity.x), py(entity.y)))
            if (entity.type == "goal") drawCircle(ring, radius * 1.6f, Offset(px(entity.x), py(entity.y)), style = Stroke(2f))
        }
        // Trilhas (último trecho de cada indivíduo).
        ui.members.forEachIndexed { index, member ->
            val points = world.trails[member.id] ?: return@forEachIndexed
            if (points.size < 2) return@forEachIndexed
            val path = Path()
            val from = (points.size - 400).coerceAtLeast(0)
            path.moveTo(px(points[from].x), py(points[from].y))
            for (i in from + 1 until points.size) path.lineTo(px(points[i].x), py(points[i].y))
            drawPath(path, memberColors[index].copy(alpha = 0.85f), style = Stroke(width = 2.dp.toPx(), cap = StrokeCap.Round))
        }
        // Indivíduos.
        val agentRadius = 7.dp.toPx()
        animatedMembers.forEachIndexed { index, member ->
            val center = Offset(px(member.x), py(member.y))
            val running = member.status == "running"
            val edge = when (member.status) {
                "success" -> Color(0xFF46C2A5)
                "running" -> ring
                else -> Color(0xFFD96C6C)
            }
            drawCircle(memberColors[index].copy(alpha = if (running) 1f else 0.55f), agentRadius, center)
            drawCircle(edge, agentRadius, center, style = Stroke(width = 2.dp.toPx()))
            labelPaint.textSize = agentRadius * 1.15f
            drawContext.canvas.nativeCanvas.drawText(
                (index + 1).toString(), center.x, center.y + labelPaint.textSize / 3f, labelPaint,
            )
        }
        drawRect(border, style = Stroke(width = 2f))
    }
}

@Composable
private fun Controls(
    ui: LiveUi, onTogglePlay: () -> Unit, onStep: () -> Unit,
    onSpeed: (LiveSpeed) -> Unit, onToggleAll: () -> Unit, onToggleExplored: () -> Unit,
    onToggleAuto: () -> Unit,
) {
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Button(onClick = onTogglePlay) {
                Text(if (ui.playing) "⏸ Pausar" else if (ui.finishedCycle != null) "▶ Próxima geração" else "▶ Continuar")
            }
            OutlinedButton(onClick = onStep, enabled = !ui.playing && !ui.loading && ui.finishedCycle == null) { Text("Passo") }
            Row(horizontalArrangement = Arrangement.End, verticalAlignment = Alignment.CenterVertically) {
                Text("mapa completo", style = MaterialTheme.typography.labelMedium)
                Switch(checked = ui.showAll, onCheckedChange = { onToggleAll() }, modifier = Modifier.padding(start = 6.dp))
            }
        }
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Switch(checked = ui.showExplored, onCheckedChange = { onToggleExplored() })
            Text("Mostrar células exploradas", style = MaterialTheme.typography.labelMedium)
        }
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Switch(checked = ui.auto, onCheckedChange = { onToggleAuto() })
            Text("Automático: segue para a próxima geração sem parar", style = MaterialTheme.typography.labelMedium)
        }
        LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            items(LiveSpeed.values().toList()) { speed ->
                FilterChip(selected = ui.speed == speed, onClick = { onSpeed(speed) }, label = { Text(speed.label) })
            }
        }
    }
}

@Composable
private fun FinishedCard(cycle: CycleSummary, members: List<LiveMember>, onNext: () -> Unit, onDiscard: () -> Unit) {
    val arrived = members.count { it.status == "success" }
    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.primaryContainer)) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(
                "Geração ${cycle.generation} concluída", style = MaterialTheme.typography.titleSmall,
                color = MaterialTheme.colorScheme.onPrimaryContainer,
            )
            Text(
                "$arrived de ${members.size} chegaram · melhor %.0f · média %.1f · diversidade %.2f".format(
                    cycle.bestScore, cycle.meanScore, cycle.diversity,
                ),
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onPrimaryContainer,
            )
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(onClick = onNext) { Text("Próxima geração") }
                TextButton(onClick = onDiscard) { Text("Descartar") }
            }
        }
    }
}

@Composable
private fun MemberRow(members: List<LiveMember>, colors: List<Color>) {
    if (members.isEmpty()) return
    LazyRow(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        items(members.size) { index ->
            val member = members[index]
            Row(
                Modifier.semantics(mergeDescendants = true) {},
                verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp),
            ) {
                ColorDot(colors[index])
                Text(
                    "${member.label} ${statusLabel(member.status)} · ${member.score} pts · ${member.knownCells} cél.",
                    style = MaterialTheme.typography.labelSmall,
                )
            }
        }
    }
}

/** Chat dos agentes: só descobertas inéditas, alertas, chegadas, fins de vida e marcos da geração. */
@Composable
private fun ChatPanel(chat: List<ChatEntry>, members: List<LiveMember>, colors: List<Color>, modifier: Modifier) {
    val listState = rememberLazyListState()
    LaunchedEffect(chat.lastOrNull()?.id) {
        if (chat.isNotEmpty()) listState.scrollToItem(chat.lastIndex)
    }
    val colorById = remember(members, colors) { members.mapIndexed { i, m -> m.id to colors[i] }.toMap() }
    Column(modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text("Chat dos agentes", style = MaterialTheme.typography.titleSmall)
        Card(
            Modifier.fillMaxWidth().weight(1f),
            colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainerHigh),
        ) {
            if (chat.isEmpty()) {
                Text(
                    "Quando alguém descobrir algo, avisar a população ou chegar ao destino, aparece aqui.",
                    style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(12.dp),
                )
            } else {
                LazyColumn(Modifier.fillMaxSize().padding(horizontal = 10.dp, vertical = 6.dp), state = listState, verticalArrangement = Arrangement.spacedBy(3.dp)) {
                    items(chat, key = { it.id }) { entry ->
                        val line = entry.line
                        val textColor = when (line.kind) {
                            "chegada", "descoberta" -> NlgTheme.colors.success
                            "alerta" -> NlgTheme.colors.warning
                            "fim", "morte" -> MaterialTheme.colorScheme.error
                            else -> MaterialTheme.colorScheme.onSurfaceVariant
                        }
                        Row(Modifier.semantics(mergeDescendants = true) {}, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text("r${line.tick}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            Text(
                                line.who, style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.Bold,
                                color = line.memberId?.let { colorById[it] } ?: MaterialTheme.colorScheme.onSurface,
                            )
                            Text(line.text, style = MaterialTheme.typography.bodySmall, color = textColor, modifier = Modifier.weight(1f))
                        }
                    }
                }
            }
        }
    }
}

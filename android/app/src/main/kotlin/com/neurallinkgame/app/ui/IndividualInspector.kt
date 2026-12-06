package com.neurallinkgame.app.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.neurallinkgame.app.Trajectory
import com.neurallinkgame.app.projectTrajectory
import com.neurallinkgame.app.labelledObservation
import com.neurallinkgame.app.GenerationMembers
import com.neurallinkgame.app.MemberInspection
import com.neurallinkgame.app.MemberSummary

private const val MaxMembersShown = 12

private fun fmt(values: List<Float>): String = values.joinToString(", ") { "%.2f".format(it) }

/**
 * Inspeção de um indivíduo gravado: atividade neural por camada, observações (sensores) e replay.
 * Somente leitura; o replay só roda quando o botão é tocado e falha com texto se a fase mudou.
 */
@Composable
fun IndividualInspector(
    members: GenerationMembers?,
    inspection: MemberInspection?,
    onInspect: (generation: Int, memberId: String) -> Unit,
    onReplay: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier.fillMaxWidth().padding(top = 8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        HorizontalDivider()
        Text("Indivíduos gravados", style = MaterialTheme.typography.titleMedium)
        val generation = members?.generation
        if (members == null) {
            Text("Carregando…", style = MaterialTheme.typography.bodySmall)
            return@Column
        }
        if (generation == null || members.members.isEmpty()) {
            Text("Nenhuma geração gravada ainda.", style = MaterialTheme.typography.bodySmall)
            return@Column
        }
        Text("Geração $generation", style = MaterialTheme.typography.bodySmall)
        members.members.take(MaxMembersShown).forEach { member -> MemberButton(member, generation, onInspect) }
        if (members.members.size > MaxMembersShown) {
            Text(
                "Mostrando ${MaxMembersShown} de ${members.members.size} indivíduos.",
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        if (inspection != null) InspectionDetail(inspection, onReplay)
    }
}

@Composable
private fun MemberButton(member: MemberSummary, generation: Int, onInspect: (Int, String) -> Unit) {
    OutlinedButton(onClick = { onInspect(generation, member.memberId) }, modifier = Modifier.fillMaxWidth()) {
        val score = member.score?.let { "%.1f".format(it) } ?: "—"
        Text("${member.memberId} · pontuação $score · ${member.status ?: "sem status"}")
    }
}

@Composable
private fun InspectionDetail(inspection: MemberInspection, onReplay: () -> Unit) {
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text("Indivíduo ${inspection.memberId}", style = MaterialTheme.typography.titleSmall)
        if (inspection.loading) {
            LinearProgressIndicator(Modifier.fillMaxWidth())
            return@Column
        }
        inspection.error?.let { Text("Falha ao carregar: $it", color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }

        inspection.trajectory?.let { TrajectoryView(it) }
        inspection.observations?.let { obs ->
            Text("Sensores: ${obs.observationSize} valores por tick, ${obs.totalInWindow} ticks gravados", style = MaterialTheme.typography.bodyMedium)
            obs.observations.lastOrNull()?.let { last ->
                val blocks = labelledObservation(obs.sensorLayout, last.values)
                if (blocks == null) {
                    Text("Último tick ${last.tick}: ${fmt(last.values)}", style = MaterialTheme.typography.bodySmall)
                    if (obs.sensorLayout == null) {
                        Text("Sem nomes de sensores: registro anterior à gravação do layout.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                } else {
                    Text("Último tick ${last.tick}:", style = MaterialTheme.typography.bodySmall)
                    blocks.forEach { (name, values) -> Text("$name: ${fmt(values)}", style = MaterialTheme.typography.bodySmall) }
                }
            }
            if (obs.truncated) Text("Lista parcial: só os primeiros ${obs.returned} ticks.", style = MaterialTheme.typography.bodySmall)
        }
        inspection.activity?.let { activity ->
            Text("Atividade neural: ${activity.totalInWindow} ticks gravados", style = MaterialTheme.typography.bodyMedium)
            if (activity.totalInWindow == 0) {
                Text("Este indivíduo não tem traces neurais gravados.", style = MaterialTheme.typography.bodySmall)
            }
            activity.layerSummary.forEach {
                Text(
                    "Camada ${it.layer}: ativação média ${"%.3f".format(it.meanAbsoluteActivation)}, máxima ${"%.3f".format(it.maximumAbsoluteActivation)}",
                    style = MaterialTheme.typography.bodySmall,
                )
            }
            activity.ticks.lastOrNull()?.let { Text("Saídas no tick ${it.tick}: ${fmt(it.outputs)}", style = MaterialTheme.typography.bodySmall) }
        }
        inspection.spec?.let { spec ->
            Text("Replay: seed ${spec.seed ?: "?"}, fase ${spec.phaseId ?: "?"} r${spec.phaseRevision ?: "?"}, ${spec.actionCount} ações", style = MaterialTheme.typography.bodyMedium)
            if (spec.replayable) {
                Button(onClick = onReplay) { Text("Reproduzir episódio") }
            } else {
                Text("Não reproduzível: ${spec.reasons.joinToString(" ")}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
            }
        }
        inspection.replay?.let { outcome ->
            val match = when (outcome.trajectoryMatches) {
                true -> "trajetória idêntica à gravada"
                false -> "trajetória diferente da gravada"
                null -> "sem trajetória gravada para comparar"
            }
            Text("Replay: ${outcome.status}, pontuação ${"%.1f".format(outcome.score)}, ${outcome.finalTick} ticks; $match.", style = MaterialTheme.typography.bodySmall)
        }
        inspection.replayError?.let { Text("Replay recusado: $it", color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
    }
}

/** Caminho gravado do indivíduo: início (círculo cheio) e fim (anel); sem mapa da fase ao fundo. */
@Composable
private fun TrajectoryView(trajectory: Trajectory) {
    Text("Trajetória: ${trajectory.totalInWindow} pontos" + (trajectory.outcome?.let { " · resultado $it" } ?: ""), style = MaterialTheme.typography.bodyMedium)
    if (trajectory.points.size < 2) {
        Text("Sem trajetória gravada para este indivíduo.", style = MaterialTheme.typography.bodySmall)
        return
    }
    val line = MaterialTheme.colorScheme.primary
    val frame = MaterialTheme.colorScheme.outlineVariant
    val first = trajectory.points.first()
    val last = trajectory.points.last()
    val description = "Trajetória de ${trajectory.memberId}: de (%.1f, %.1f) no tick ${first.tick} a (%.1f, %.1f) no tick ${last.tick}."
        .format(first.x, first.y, last.x, last.y)
    Canvas(Modifier.fillMaxWidth().height(180.dp).semantics { contentDescription = description }) {
        drawRect(frame, style = Stroke(width = 1f))
        val projected = projectTrajectory(trajectory.points, trajectory.bounds, size.width, size.height)
        if (projected.size < 2) return@Canvas
        val path = Path()
        projected.forEachIndexed { i, (x, y) -> if (i == 0) path.moveTo(x, y) else path.lineTo(x, y) }
        drawPath(path, line, style = Stroke(width = 4f))
        drawCircle(line, radius = 8f, center = Offset(projected.first().first, projected.first().second))
        drawCircle(line, radius = 10f, center = Offset(projected.last().first, projected.last().second), style = Stroke(width = 3f))
    }
    if (trajectory.truncated) {
        Text("Desenhando ${trajectory.returned} de ${trajectory.totalInWindow} pontos.", style = MaterialTheme.typography.bodySmall)
    }
}

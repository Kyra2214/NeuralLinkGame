package com.neurallinkgame.app.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.neurallinkgame.app.editor.EditorDraft

/** Menu de início de uma fase nova: nome e tamanho da grade (quadrados por lado). */
@Composable
fun PhaseSetupScreen(onStart: (name: String, cols: Int, rows: Int) -> Unit, onCancel: () -> Unit) {
    var name by rememberSaveable { mutableStateOf("Nova fase") }
    var colsText by rememberSaveable { mutableStateOf("10") }
    var rowsText by rememberSaveable { mutableStateOf("10") }
    val cols = colsText.toIntOrNull()
    val rows = rowsText.toIntOrNull()
    val sizeOk = cols != null && rows != null && cols in 1..EditorDraft.MAX_SIDE && rows in 1..EditorDraft.MAX_SIDE
    val valid = sizeOk && name.isNotBlank()
    val numbers = KeyboardOptions(keyboardType = KeyboardType.Number)
    ScreenContainer {
        Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text("Nova fase", style = MaterialTheme.typography.headlineSmall)
            Text(
                "Escolha o tamanho da grade. Cada quadrado mede 1 unidade do mundo; no próximo passo você marca " +
                    "o ponto de partida (A), a chegada (B) e coloca paredes e obstáculos.",
                style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            OutlinedTextField(
                name, { name = it }, label = { Text("Nome da fase") }, singleLine = true, modifier = Modifier.fillMaxWidth(),
            )
            Text("Tamanho da grade", style = MaterialTheme.typography.titleSmall)
            LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                items(EditorDraft.PRESETS) { side ->
                    FilterChip(
                        selected = colsText == side.toString() && rowsText == side.toString(),
                        onClick = { colsText = side.toString(); rowsText = side.toString() },
                        label = { Text("$side × $side") },
                    )
                }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                OutlinedTextField(
                    colsText, { colsText = it.filter(Char::isDigit).take(4) }, label = { Text("Colunas") }, singleLine = true,
                    keyboardOptions = numbers, isError = cols == null || cols !in 1..EditorDraft.MAX_SIDE, modifier = Modifier.weight(1f),
                )
                Text("×")
                OutlinedTextField(
                    rowsText, { rowsText = it.filter(Char::isDigit).take(4) }, label = { Text("Linhas") }, singleLine = true,
                    keyboardOptions = numbers, isError = rows == null || rows !in 1..EditorDraft.MAX_SIDE, modifier = Modifier.weight(1f),
                )
            }
            Text(
                if (sizeOk) "%,d quadrados. Em grades grandes, use o zoom para tocar nos quadrados.".format(cols!!.toLong() * rows!!)
                else "Use de 1 a ${EditorDraft.MAX_SIDE} quadrados por lado.",
                style = MaterialTheme.typography.bodySmall,
                color = if (sizeOk) MaterialTheme.colorScheme.onSurfaceVariant else MaterialTheme.colorScheme.error,
            )
            if (sizeOk) GridMiniature(cols!!, rows!!)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedButton(onClick = onCancel) { Text("Cancelar") }
                Button(onClick = { onStart(name.trim(), cols!!, rows!!) }, enabled = valid) { Text("Continuar") }
            }
        }
    }
}

/** Miniatura da grade na proporção escolhida (até 20 divisões por lado, para ficar legível). */
@Composable
private fun GridMiniature(cols: Int, rows: Int) {
    val line = MaterialTheme.colorScheme.outlineVariant
    val border = MaterialTheme.colorScheme.primary
    val ratio = (cols.toFloat() / rows).coerceIn(0.2f, 5f)
    // O Box limita a área; o Canvas escolhe o maior tamanho com a proporção certa que caiba em 220dp de altura.
    Box(Modifier.fillMaxWidth().heightIn(max = 220.dp), contentAlignment = Alignment.Center) {
    Canvas(
        Modifier.heightIn(max = 220.dp).aspectRatio(ratio)
            .semantics { contentDescription = "Miniatura da grade de $cols por $rows quadrados" },
    ) {
        val stepsX = minOf(cols, 20)
        val stepsY = minOf(rows, 20)
        for (i in 1 until stepsX) drawLine(line, Offset(size.width * i / stepsX, 0f), Offset(size.width * i / stepsX, size.height), 1f)
        for (i in 1 until stepsY) drawLine(line, Offset(0f, size.height * i / stepsY), Offset(size.width, size.height * i / stepsY), 1f)
        drawRect(border, style = Stroke(width = 3f))
    }
    }
}

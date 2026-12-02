package com.neurallinkgame.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

/** Importação/exportação de NLGBundle usando o seletor de arquivos do Android. */
@Composable
fun DataScreen(
    onImport: () -> Unit,
    onExport: () -> Unit,
) {
    ScreenContainer {
        Column(
            Modifier.fillMaxSize().padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text("Dados e backups", style = MaterialTheme.typography.headlineSmall)
            Text(
                "Exporte fases, experimentos, gerações, conhecimento e checkpoints para um pacote portátil NLGBundle. " +
                    "A importação verifica o pacote antes de adicionar os arquivos e não sobrescreve dados existentes.",
                style = MaterialTheme.typography.bodyMedium,
            )
            Button(onClick = onExport, modifier = Modifier.fillMaxWidth()) {
                Text("Exportar projeto")
            }
            OutlinedButton(onClick = onImport, modifier = Modifier.fillMaxWidth()) {
                Text("Importar pacote")
            }
            Text(
                "Os arquivos são escolhidos por meio do seletor seguro do Android. O aplicativo não solicita acesso amplo ao armazenamento.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

package com.neurallinkgame.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

/**
 * Tela de integração: apenas confirma a ponte com o núcleo (`api.info`).
 * A interface Compose do laboratório (fases, episódio, população) é um item separado do roadmap.
 */
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val bridge = CoreBridge(applicationContext)
        setContent { MaterialTheme { Surface(Modifier.fillMaxSize()) { CoreStatus(bridge) } } }
    }
}

@Composable
private fun CoreStatus(bridge: CoreBridge) {
    var text by remember { mutableStateOf("Iniciando o núcleo Python…") }
    LaunchedEffect(Unit) {
        text = runCatching { bridge.call("api.info").toString(2) }
            .getOrElse { "Falha ao iniciar o núcleo: ${it.message}" }
    }
    Column(Modifier.padding(24.dp)) {
        Text("NeuralLinkGame", style = MaterialTheme.typography.headlineSmall)
        Text(text, style = MaterialTheme.typography.bodySmall)
    }
}

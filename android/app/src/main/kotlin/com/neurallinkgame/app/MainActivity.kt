package com.neurallinkgame.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import com.neurallinkgame.app.ui.NlgApp

/**
 * Interface do laboratório: fases, experimentos e histórico, sempre pela fachada do núcleo
 * (`CoreBridge` → `NlgRepository` → `NlgViewModel`). Nenhuma regra de simulação vive aqui.
 */
class MainActivity : ComponentActivity() {
    private val viewModel: NlgViewModel by viewModels {
        NlgViewModel.Factory(NlgRepository(CoreBridge(applicationContext)))
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        setContent { NlgApp(viewModel, onBackgroundRun = { id -> ExperimentForegroundService.start(this, id) }) }
    }
}

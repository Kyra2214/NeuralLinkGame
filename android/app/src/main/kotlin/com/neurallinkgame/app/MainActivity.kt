package com.neurallinkgame.app

import android.Manifest
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.core.content.ContextCompat
import com.neurallinkgame.app.ui.NlgApp

/**
 * Interface do laboratório: fases, experimentos e histórico, sempre pela fachada do núcleo
 * (`CoreBridge` → `NlgRepository` → `NlgViewModel`). Nenhuma regra de simulação vive aqui.
 */
class MainActivity : ComponentActivity() {
    private var pendingBackgroundExperimentId: String? = null
    private val notificationPermission = registerForActivityResult(
        ActivityResultContracts.RequestPermission(),
    ) { _ ->
        pendingBackgroundExperimentId?.let { id ->
            pendingBackgroundExperimentId = null
            ExperimentForegroundService.start(this, id)
        }
    }

    private val backgroundRunReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context?, intent: Intent?) {
            val id = intent?.getStringExtra(ExperimentForegroundService.EXTRA_EXPERIMENT_ID) ?: return
            val running = intent.getBooleanExtra(ExperimentForegroundService.EXTRA_RUNNING, false)
            val error = intent.getStringExtra(ExperimentForegroundService.EXTRA_ERROR)
            viewModel.setBackgroundExperiment(id, running)
            if (!error.isNullOrBlank()) viewModel.notify(error)
        }
    }

    override fun onStart() {
        super.onStart()
        ContextCompat.registerReceiver(
            this,
            backgroundRunReceiver,
            IntentFilter(ExperimentForegroundService.ACTION_STATE_CHANGED),
            ContextCompat.RECEIVER_NOT_EXPORTED,
        )
        val currentId = ExperimentForegroundService.currentExperimentId(this)
        viewModel.setBackgroundExperiment(currentId, currentId != null)
    }

    override fun onStop() {
        unregisterReceiver(backgroundRunReceiver)
        super.onStop()
    }

    private fun startBackgroundExperiment(id: String) {
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) !=
            PackageManager.PERMISSION_GRANTED
        ) {
            pendingBackgroundExperimentId = id
            notificationPermission.launch(Manifest.permission.POST_NOTIFICATIONS)
        } else {
            ExperimentForegroundService.start(this, id)
        }
    }
    private val viewModel: NlgViewModel by viewModels {
        NlgViewModel.Factory(NlgRepository(CoreBridge(applicationContext)))
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        setContent {
            NlgApp(
                viewModel,
                onBackgroundRun = ::startBackgroundExperiment,
                onBackgroundStop = { ExperimentForegroundService.stop(this) },
            )
        }
    }
}

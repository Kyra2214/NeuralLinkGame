package com.neurallinkgame.app

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.os.PowerManager
import android.os.Process
import androidx.core.app.NotificationCompat
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject

/**
 * Mantém experimentos ativos enquanto o app fica em segundo plano.
 * O núcleo persiste o checkpoint ao concluir cada geração. Se o processo for encerrado
 * durante uma geração, experiments.resume recupera o último checkpoint íntegro.
 */
class ExperimentForegroundService : Service() {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    @Volatile private var stopAfterGeneration = false
    private var runJob: kotlinx.coroutines.Job? = null
    private var activeExperimentId: String? = null
    private lateinit var bridge: CoreBridge
    private var wakeLock: PowerManager.WakeLock? = null

    override fun onCreate() {
        super.onCreate()
        bridge = CoreBridge(applicationContext)
        createNotificationChannel()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_STOP -> {
                stopAfterGeneration = true
                getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE)
                    .edit().putBoolean(KEY_STOP_REQUESTED, true).commit()
                updateNotification("Parada solicitada. A geração atual será concluída.")
                return START_STICKY
            }
            ACTION_START, null -> {
                val id = intent?.getStringExtra(EXTRA_EXPERIMENT_ID)
                    ?: getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE)
                        .getString(KEY_EXPERIMENT_ID, null)
                if (id.isNullOrBlank()) {
                    stopSelf(startId)
                    return START_NOT_STICKY
                }
                if (runJob?.isActive == true && activeExperimentId != null && activeExperimentId != id) {
                    updateNotification("O experimento $activeExperimentId já está em execução.")
                    return START_STICKY
                }
                getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE)
                    .edit().putString(KEY_EXPERIMENT_ID, id).putInt(KEY_PROCESS_ID, Process.myPid()).commit()
                stopAfterGeneration = if (intent == null) {
                    getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE)
                        .getBoolean(KEY_STOP_REQUESTED, false)
                } else {
                    getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE)
                        .edit().putBoolean(KEY_STOP_REQUESTED, false).commit()
                    false
                }
                startAsForeground()
                acquireCpuWakeLock()
                if (runJob?.isActive != true) {
                    activeExperimentId = id
                    broadcastRunState(id, true)
                    runJob = scope.launch { runExperiment(id, startId) }
                }
                return START_STICKY
            }
            else -> return START_NOT_STICKY
        }
    }

    private suspend fun runExperiment(experimentId: String, startId: Int) {
        var failureMessage: String? = null
        try {
            val params = JSONObject().put("experiment_id", experimentId)
            var current = checkedCall("experiments.status", params)
            if (!current.optBoolean("active")) {
                current = checkedCall("experiments.resume", params)
            }
            broadcastRunState(experimentId, true)

            var generation = current.optInt("generation", 0)
            updateNotification("Preparando experimento $experimentId…")
            while (scope.isActive) {
                // Se a parada foi pedida, não inicia uma geração nova; se já existe LiveRun,
                // continua os lotes até generation_finished para respeitar a fronteira segura.
                val frame = checkedCall("experiments.live_frame", params)
                val liveActive = frame.optBoolean("live")
                if (stopAfterGeneration && !liveActive) break

                var generationFinished = true
                val result = if (liveActive) {
                    val liveResponse = checkedCall(
                        "experiments.live_step",
                        JSONObject().put("experiment_id", experimentId).put("steps", MAX_LIVE_STEPS),
                    )
                    generationFinished = liveResponse.optBoolean("generation_finished", false)
                    liveResponse.optJSONObject("status") ?: liveResponse
                } else {
                    checkedCall("experiments.run_generation", params)
                }

                val statusGeneration = result.optInt("generation", generation)
                generation = if (generationFinished) {
                    result.optJSONObject("last_cycle")?.optInt("generation", statusGeneration) ?: statusGeneration
                } else {
                    statusGeneration
                }
                updateNotification(
                    if (generationFinished) {
                        "Experimento $experimentId · geração $generation concluída"
                    } else {
                        "Experimento $experimentId · executando geração $generation"
                    },
                )
                if (!result.optBoolean("active", true)) break
                if (stopAfterGeneration && generationFinished) break
            }
            updateNotification(
                if (stopAfterGeneration) "Execução pausada após a geração $generation."
                else "Experimento $experimentId finalizado.",
            )
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: Throwable) {
            val message = "Execução pausada: " + (error.message ?: "erro desconhecido")
            failureMessage = message
            updateNotification(message, ongoing = false)
        } finally {
            getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE)
                .edit().remove(KEY_EXPERIMENT_ID).remove(KEY_PROCESS_ID).putBoolean(KEY_STOP_REQUESTED, false).commit()
            broadcastRunState(experimentId, false, failureMessage)
            activeExperimentId = null
            releaseCpuWakeLock()
            stopForeground(
                if (failureMessage != null) STOP_FOREGROUND_DETACH else STOP_FOREGROUND_REMOVE,
            )
            stopSelf(startId)
        }
    }

    private suspend fun checkedCall(method: String, params: JSONObject): JSONObject =
        withContext(Dispatchers.Default) {
            val response = bridge.call(method, params)
            if (!response.optBoolean("ok")) {
                val error = response.optJSONObject("error")
                throw IllegalStateException(error?.optString("message") ?: "Falha em $method.")
            }
            response.getJSONObject("result")
        }

    private fun startAsForeground() {
        val notification = buildNotification("Iniciando experimento…")
        if (Build.VERSION.SDK_INT >= 34) {
            startForeground(NOTIFICATION_ID, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
        } else {
            startForeground(NOTIFICATION_ID, notification)
        }
    }

    private fun acquireCpuWakeLock() {
        if (wakeLock?.isHeld == true) return
        val powerManager = getSystemService(PowerManager::class.java)
        wakeLock = powerManager.newWakeLock(
            PowerManager.PARTIAL_WAKE_LOCK,
            "NeuralLinkGame:Experiment",
        ).apply { setReferenceCounted(false); acquire() }
    }

    private fun releaseCpuWakeLock() {
        wakeLock?.let { lock -> if (lock.isHeld) lock.release() }
        wakeLock = null
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(CHANNEL_ID, "Experimentos em execução", NotificationManager.IMPORTANCE_LOW)
                .apply {
                    description = "Progresso dos experimentos NeuralLinkGame em segundo plano."
                    setShowBadge(false)
                }
            getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
        }
    }

    private fun buildNotification(message: String, ongoing: Boolean = true): Notification {
        val builder = NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(android.R.drawable.ic_media_play)
            .setContentTitle("NeuralLinkGame")
            .setContentText(message)
            .setStyle(NotificationCompat.BigTextStyle().bigText(message))
            .setOngoing(ongoing)
            .setOnlyAlertOnce(true)
        if (ongoing) {
            val stopIntent = Intent(this, ExperimentForegroundService::class.java).apply { action = ACTION_STOP }
            val stopPendingIntent = PendingIntent.getService(
                this, 0, stopIntent, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
            )
            builder.addAction(android.R.drawable.ic_media_pause, "Parar após geração", stopPendingIntent)
        }
        return builder.build()
    }

    private fun broadcastRunState(experimentId: String, running: Boolean, error: String? = null) {
        sendBroadcast(
            Intent(ACTION_STATE_CHANGED).setPackage(packageName)
                .putExtra(EXTRA_EXPERIMENT_ID, experimentId)
                .putExtra(EXTRA_RUNNING, running)
                .putExtra(EXTRA_ERROR, error),
        )
    }

    private fun updateNotification(message: String, ongoing: Boolean = true) {
        getSystemService(NotificationManager::class.java)
            .notify(NOTIFICATION_ID, buildNotification(message, ongoing))
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onDestroy() {
        releaseCpuWakeLock()
        scope.cancel()
        super.onDestroy()
    }

    companion object {
        const val ACTION_START = "com.neurallinkgame.app.action.START_BACKGROUND"
        const val ACTION_STOP = "com.neurallinkgame.app.action.STOP_BACKGROUND"
        const val ACTION_STATE_CHANGED = "com.neurallinkgame.app.action.BACKGROUND_STATE_CHANGED"
        const val EXTRA_EXPERIMENT_ID = "experiment_id"
        const val EXTRA_RUNNING = "running"
        const val EXTRA_ERROR = "error"
        private const val CHANNEL_ID = "nlg_experiments"
        private const val NOTIFICATION_ID = 7401
        private const val MAX_LIVE_STEPS = 500
        private const val PREFERENCES = "nlg_background_run"
        private const val KEY_EXPERIMENT_ID = "experiment_id"
        private const val KEY_STOP_REQUESTED = "stop_requested"
        private const val KEY_PROCESS_ID = "process_id"

        fun start(context: Context, experimentId: String) {
            val intent = Intent(context, ExperimentForegroundService::class.java).apply {
                action = ACTION_START
                putExtra(EXTRA_EXPERIMENT_ID, experimentId)
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) context.startForegroundService(intent)
            else context.startService(intent)
        }

        fun stop(context: Context) {
            context.startService(Intent(context, ExperimentForegroundService::class.java).apply { action = ACTION_STOP })
        }

        fun currentExperimentId(context: Context): String? {
            val preferences = context.getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE)
            if (preferences.getInt(KEY_PROCESS_ID, -1) != Process.myPid()) return null
            return preferences.getString(KEY_EXPERIMENT_ID, null)
        }
    }
}

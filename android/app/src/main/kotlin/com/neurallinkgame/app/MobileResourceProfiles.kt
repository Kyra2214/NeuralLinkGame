package com.neurallinkgame.app

import android.app.ActivityManager
import android.content.Context
import android.os.Build
import android.os.Debug
import android.os.PowerManager
import org.json.JSONObject
import kotlin.math.max
import kotlin.math.min

/** Presets móveis conservadores; os limites efetivos são registrados no manifesto do experimento. */
enum class MobileResourceProfile(
    val id: String,
    val label: String,
    val description: String,
    val maxPopulationSize: Int,
    val maxPopulationSteps: Int,
    val maxWallSeconds: Double,
    val memoryHeadroomRatio: Double,
) {
    ECONOMY("economy", "Econômico", "Menor população e menor pressão de memória/energia.", 8, 50_000, 600.0, 0.15),
    BALANCED("balanced", "Equilibrado", "Equilíbrio entre tamanho da população e duração.", 16, 100_000, 1_200.0, 0.25),
    PERFORMANCE("performance", "Desempenho", "Maior teto de população e memória; pode aquecer mais o aparelho.", 32, 200_000, 1_800.0, 0.35);

    companion object {
        fun fromId(id: String): MobileResourceProfile =
            entries.firstOrNull { it.id == id } ?: BALANCED
    }
}

object MobileResourceProfiles {
    private const val MIB = 1024L * 1024L

    /**
     * Converte o preset para ExecutionBudget. PSS/heap fornecem uma linha de base;
     * a folga varia por perfil e é limitada pela memória disponível/física.
     *
     * Battery Saver ou temperatura moderada reduzem um nível; temperatura severa
     * força o perfil econômico. max_workers=1 mantém o caminho Android serial até
     * que benchmark em aparelho comprove que paralelismo vale o custo térmico.
     */
    fun effectiveProfile(context: Context, requestedId: String): MobileResourceProfile {
        val requested = MobileResourceProfile.fromId(requestedId)
        val power = context.getSystemService(PowerManager::class.java)
        val thermal = if (Build.VERSION.SDK_INT >= 29) power.currentThermalStatus else 0
        return when {
            Build.VERSION.SDK_INT >= 29 && thermal >= PowerManager.THERMAL_STATUS_SEVERE ->
                MobileResourceProfile.ECONOMY
            power.isPowerSaveMode || (Build.VERSION.SDK_INT >= 29 &&
                thermal >= PowerManager.THERMAL_STATUS_MODERATE) ->
                when (requested) {
                    MobileResourceProfile.PERFORMANCE -> MobileResourceProfile.BALANCED
                    else -> MobileResourceProfile.ECONOMY
                }
            else -> requested
        }
    }

    fun toExecutionBudget(context: Context, requestedId: String): JSONObject {
        val effective = effectiveProfile(context, requestedId)
        val activityManager = context.getSystemService(ActivityManager::class.java)
        val memory = ActivityManager.MemoryInfo().also(activityManager::getMemoryInfo)
        val pssBytes = Debug.getPss().toLong() * 1024L
        val heapLimit = Runtime.getRuntime().maxMemory()
        val baseline = max(pssBytes, heapLimit)
        val availableHeadroom = (memory.availMem * effective.memoryHeadroomRatio).toLong()
        val physicalCap = (memory.totalMem * 0.35).toLong()
        val headroom = max(384L * MIB, min(availableHeadroom, physicalCap))
        val maxMemoryBytes = baseline + headroom

        return JSONObject()
            .put("max_population_steps", effective.maxPopulationSteps)
            .put("max_wall_seconds", effective.maxWallSeconds)
            .put("max_workers", 1)
            .put("max_population_size", effective.maxPopulationSize)
            .put("max_memory_bytes", maxMemoryBytes)
    }
}

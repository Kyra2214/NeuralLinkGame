package com.neurallinkgame.app.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color

/** Cores semânticas além do esquema Material: estados e séries de gráfico (paleta em `docs/BRAND_IDENTITY.md`). */
data class NlgColors(
    val success: Color,
    val warning: Color,
    val info: Color,
    /** Séries de gráfico e categorias; sempre acompanhadas de rótulo de texto (nunca só cor). */
    val series: List<Color>,
)

private val DarkNlgColors = NlgColors(
    success = Color(0xFF46C2A5),
    warning = Color(0xFFE3A64B),
    info = Color(0xFF4D9DE0),
    series = listOf(Color(0xFF4D9DE0), Color(0xFF46C2A5), Color(0xFFE3A64B), Color(0xFFB79CE6), Color(0xFFD96C6C), Color(0xFF94A3B8)),
)

private val LightNlgColors = NlgColors(
    success = Color(0xFF0B7A63),
    warning = Color(0xFF8A5A00),
    info = Color(0xFF1F6FB5),
    series = listOf(Color(0xFF1F6FB5), Color(0xFF0B7A63), Color(0xFFB36B00), Color(0xFF7A55C2), Color(0xFFB3373D), Color(0xFF64748B)),
)

private val DarkScheme = darkColorScheme(
    primary = Color(0xFF46C2A5), onPrimary = Color(0xFF06241D),
    primaryContainer = Color(0xFF12453A), onPrimaryContainer = Color(0xFFBFEFE3),
    secondary = Color(0xFF4D9DE0), onSecondary = Color(0xFF06192B),
    secondaryContainer = Color(0xFF1B3B57), onSecondaryContainer = Color(0xFFD1E6F8),
    tertiary = Color(0xFFE3A64B), onTertiary = Color(0xFF2B1B00),
    background = Color(0xFF101820), onBackground = Color(0xFFF1F5F9),
    surface = Color(0xFF101820), onSurface = Color(0xFFF1F5F9),
    surfaceVariant = Color(0xFF1E293B), onSurfaceVariant = Color(0xFFA9B6C6),
    surfaceContainerLowest = Color(0xFF0C131A), surfaceContainerLow = Color(0xFF131C27),
    surfaceContainer = Color(0xFF172130), surfaceContainerHigh = Color(0xFF1B2638),
    surfaceContainerHighest = Color(0xFF1E293B),
    outline = Color(0xFF64748B), outlineVariant = Color(0xFF334155),
    error = Color(0xFFD96C6C), onError = Color(0xFF2B0A0A),
    errorContainer = Color(0xFF4A1F1F), onErrorContainer = Color(0xFFF6CFCF),
)

private val LightScheme = lightColorScheme(
    primary = Color(0xFF0B7A63), onPrimary = Color(0xFFFFFFFF),
    primaryContainer = Color(0xFFC6F0E4), onPrimaryContainer = Color(0xFF00382D),
    secondary = Color(0xFF1F6FB5), onSecondary = Color(0xFFFFFFFF),
    secondaryContainer = Color(0xFFD3E6F8), onSecondaryContainer = Color(0xFF0B2A47),
    tertiary = Color(0xFF8A5A00), onTertiary = Color(0xFFFFFFFF),
    background = Color(0xFFF6F8FA), onBackground = Color(0xFF101820),
    surface = Color(0xFFF6F8FA), onSurface = Color(0xFF101820),
    surfaceVariant = Color(0xFFE6EBF1), onSurfaceVariant = Color(0xFF475569),
    surfaceContainerLowest = Color(0xFFFFFFFF), surfaceContainerLow = Color(0xFFF1F4F8),
    surfaceContainer = Color(0xFFEBEFF4), surfaceContainerHigh = Color(0xFFE6EBF1),
    surfaceContainerHighest = Color(0xFFE0E6ED),
    outline = Color(0xFF64748B), outlineVariant = Color(0xFFCBD5E1),
    error = Color(0xFFB3373D), onError = Color(0xFFFFFFFF),
    errorContainer = Color(0xFFF8D9DA), onErrorContainer = Color(0xFF410E11),
)

private val LocalNlgColors = staticCompositionLocalOf { DarkNlgColors }

/** Acesso às cores semânticas do tema atual: `NlgTheme.colors.success`. */
object NlgTheme {
    val colors: NlgColors
        @Composable @ReadOnlyComposable get() = LocalNlgColors.current
}

/** Tema da marca; segue o modo claro/escuro do sistema. */
@Composable
fun NlgTheme(dark: Boolean = isSystemInDarkTheme(), content: @Composable () -> Unit) {
    CompositionLocalProvider(LocalNlgColors provides if (dark) DarkNlgColors else LightNlgColors) {
        MaterialTheme(colorScheme = if (dark) DarkScheme else LightScheme, content = content)
    }
}

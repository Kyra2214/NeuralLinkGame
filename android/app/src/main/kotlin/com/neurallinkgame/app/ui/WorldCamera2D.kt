package com.neurallinkgame.app.ui

import androidx.compose.ui.geometry.Offset
import kotlin.math.min

/**
 * Câmera ortográfica que ajusta o mundo inteiro ao viewport sem deformar suas proporções.
 * A origem do mundo fica no canto inferior esquerdo; a tela usa origem no canto superior esquerdo.
 */
internal data class WorldCamera2D private constructor(
    val scale: Float,
    val offset: Offset,
    val worldWidth: Float,
    val worldHeight: Float,
) {
    fun worldToScreen(x: Float, y: Float): Offset =
        Offset(offset.x + x * scale, offset.y + (worldHeight - y) * scale)

    fun screenToWorld(x: Float, y: Float): Offset =
        Offset((x - offset.x) / scale, worldHeight - (y - offset.y) / scale)

    fun worldLength(length: Float): Float = length * scale

    companion object {
        fun fit(
            viewportWidth: Float,
            viewportHeight: Float,
            worldWidth: Float,
            worldHeight: Float,
        ): WorldCamera2D {
            require(viewportWidth.isFinite() && viewportWidth > 0f)
            require(viewportHeight.isFinite() && viewportHeight > 0f)
            require(worldWidth.isFinite() && worldWidth > 0f)
            require(worldHeight.isFinite() && worldHeight > 0f)
            val scale = min(viewportWidth / worldWidth, viewportHeight / worldHeight)
            val renderedWidth = worldWidth * scale
            val renderedHeight = worldHeight * scale
            return WorldCamera2D(
                scale = scale,
                offset = Offset(
                    (viewportWidth - renderedWidth) / 2f,
                    (viewportHeight - renderedHeight) / 2f,
                ),
                worldWidth = worldWidth,
                worldHeight = worldHeight,
            )
        }
    }
}

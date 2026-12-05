package com.neurallinkgame.app.ui

import org.junit.Assert.assertEquals
import org.junit.Test

class WorldCamera2DTest {
    @Test
    fun fitUsesOneScaleAndCentersLetterboxedWorld() {
        val camera = WorldCamera2D.fit(
            viewportWidth = 300f,
            viewportHeight = 200f,
            worldWidth = 100f,
            worldHeight = 20f,
        )

        assertEquals(3f, camera.scale, 0.0001f)
        assertEquals(0f, camera.offset.x, 0.0001f)
        assertEquals(70f, camera.offset.y, 0.0001f)
        assertEquals(300f, camera.worldToScreen(100f, 20f).x, 0.0001f)
        assertEquals(70f, camera.worldToScreen(100f, 20f).y, 0.0001f)
    }

    @Test
    fun worldAndScreenCoordinatesRoundTrip() {
        val camera = WorldCamera2D.fit(360f, 240f, 30f, 20f)
        val screen = camera.worldToScreen(12.5f, 7.25f)
        val world = camera.screenToWorld(screen.x, screen.y)

        assertEquals(12.5f, world.x, 0.0001f)
        assertEquals(7.25f, world.y, 0.0001f)
    }

    @Test(expected = IllegalArgumentException::class)
    fun rejectsEmptyViewport() {
        WorldCamera2D.fit(0f, 200f, 10f, 10f)
    }
}

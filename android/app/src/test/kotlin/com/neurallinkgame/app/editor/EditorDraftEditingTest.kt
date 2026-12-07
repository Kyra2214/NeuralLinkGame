package com.neurallinkgame.app.editor

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class EditorDraftEditingTest {
    private fun draft() = EditorDraft(
        name = "Edição",
        cols = 10,
        rows = 10,
        start = Cell(0, 0),
        goal = Cell(9, 9),
        blocks = listOf(GridBlock(BlockType.Wall, 2, 2, 2, 1)),
    )

    @Test
    fun moveBlockKeepsShapeAndType() {
        val result = draft().moveBlock(0, 3, 2)

        assertNull(result.error)
        assertEquals(GridBlock(BlockType.Wall, 5, 4, 2, 1), result.draft.blocks.single())
    }

    @Test
    fun moveBlockRejectsOverlapWithOtherBlocks() {
        val original = draft().copy(
            blocks = listOf(
                GridBlock(BlockType.Wall, 2, 2, 2, 1),
                GridBlock(BlockType.Obstacle, 5, 2, 1, 1),
            ),
        )

        val result = original.moveBlock(0, 3, 0)

        assertNotNull(result.error)
        assertEquals(original.blocks, result.draft.blocks)
    }

    @Test
    fun duplicateBlockCreatesIndependentAdjacentCopy() {
        val result = draft().duplicateBlock(0)

        assertNull(result.error)
        assertEquals(2, result.draft.blocks.size)
        assertEquals(GridBlock(BlockType.Wall, 3, 3, 2, 1), result.draft.blocks.last())
    }

    @Test
    fun duplicateBlockRejectsOccupiedSpace() {
        val original = draft().copy(
            blocks = listOf(
                GridBlock(BlockType.Wall, 2, 2, 2, 1),
                GridBlock(BlockType.Obstacle, 3, 3, 2, 1),
            ),
        )

        val result = original.duplicateBlock(0)

        assertNotNull(result.error)
        assertEquals(original.blocks, result.draft.blocks)
    }

    @Test
    fun removeBlockDeletesOnlySelectedBlock() {
        val original = draft().copy(
            blocks = listOf(
                GridBlock(BlockType.Wall, 2, 2, 2, 1),
                GridBlock(BlockType.Hazard, 6, 6, 1, 1),
            ),
        )

        val result = original.removeBlock(0)

        assertNull(result.error)
        assertEquals(listOf(GridBlock(BlockType.Hazard, 6, 6, 1, 1)), result.draft.blocks)
    }


    @Test
    fun rotateBlockSwapsOccupiedGridFootprint() {
        val result = draft().rotateBlock(0)

        assertNull(result.error)
        val rotated = result.draft.blocks.single()
        assertEquals(90.0, rotated.rotationDegrees, 0.0001)
        assertEquals(1, rotated.footprintWidth)
        assertEquals(2, rotated.footprintHeight)
        assertEquals(true, rotated.covers(Cell(2, 3)))
        assertEquals(false, rotated.covers(Cell(3, 2)))
    }

    @Test
    fun rotateBlockRejectsCollisionAndKeepsOriginalDraft() {
        val original = draft().copy(
            blocks = listOf(
                GridBlock(BlockType.Wall, 2, 2, 2, 1),
                GridBlock(BlockType.Obstacle, 2, 3, 1, 1),
            ),
        )

        val result = original.rotateBlock(0)

        assertNotNull(result.error)
        assertEquals(original.blocks, result.draft.blocks)
    }


    @Test
    fun moveBlocksMovesSelectionAsOneGroup() {
        val original = draft().copy(
            blocks = listOf(
                GridBlock(BlockType.Wall, 1, 1, 1, 1),
                GridBlock(BlockType.Obstacle, 4, 1, 2, 1),
            ),
        )

        val result = original.moveBlocks(setOf(0, 1), 2, 3)

        assertNull(result.error)
        assertEquals(
            listOf(
                GridBlock(BlockType.Wall, 3, 4, 1, 1),
                GridBlock(BlockType.Obstacle, 6, 4, 2, 1),
            ),
            result.draft.blocks,
        )
    }

    @Test
    fun duplicateBlocksKeepsRelativePositions() {
        val original = draft().copy(
            blocks = listOf(
                GridBlock(BlockType.Wall, 1, 1, 1, 1),
                GridBlock(BlockType.Obstacle, 4, 1, 2, 1),
            ),
        )

        val result = original.duplicateBlocks(setOf(0, 1))

        assertNull(result.error)
        assertEquals(4, result.draft.blocks.size)
        assertEquals(GridBlock(BlockType.Wall, 2, 2, 1, 1), result.draft.blocks[2])
        assertEquals(GridBlock(BlockType.Obstacle, 5, 2, 2, 1), result.draft.blocks[3])
    }

    @Test
    fun removeBlocksDeletesAllAndOnlySelectedIndices() {
        val original = draft().copy(
            blocks = listOf(
                GridBlock(BlockType.Wall, 1, 1, 1, 1),
                GridBlock(BlockType.Obstacle, 4, 1, 2, 1),
                GridBlock(BlockType.Hazard, 7, 7, 1, 1),
            ),
        )

        val result = original.removeBlocks(setOf(0, 2))

        assertNull(result.error)
        assertEquals(listOf(GridBlock(BlockType.Obstacle, 4, 1, 2, 1)), result.draft.blocks)
    }


    @Test
    fun pasteBlocksPreservesTypesRotationAndRelativeLayout() {
        val original = draft()
        val clipboard = listOf(
            GridBlock(BlockType.Wall, 1, 1, 2, 1, 90.0),
            GridBlock(BlockType.Hazard, 4, 1, 1, 1),
        )

        val result = original.pasteBlocks(clipboard, deltaCol = 2, deltaRow = 3)

        assertNull(result.error)
        assertEquals(GridBlock(BlockType.Wall, 3, 4, 2, 1, 90.0), result.draft.blocks[1])
        assertEquals(GridBlock(BlockType.Hazard, 6, 4, 1, 1), result.draft.blocks[2])
    }

    @Test
    fun pasteBlocksRejectsOutOfBoundsWithoutChangingDraft() {
        val original = draft()
        val clipboard = listOf(GridBlock(BlockType.Wall, 8, 8, 2, 1))

        val result = original.pasteBlocks(clipboard, deltaCol = 1, deltaRow = 1)

        assertNotNull(result.error)
        assertEquals(original.blocks, result.draft.blocks)
    }


    @Test
    fun updateBlockChangesTypeAndDimensions() {
        val result = draft().updateBlock(0, BlockType.Hazard, 3, 2)

        assertNull(result.error)
        assertEquals(GridBlock(BlockType.Hazard, 2, 2, 3, 2), result.draft.blocks.single())
    }

    @Test
    fun updateBlockRejectsOverlapWithoutChangingDraft() {
        val original = draft().copy(
            blocks = listOf(
                GridBlock(BlockType.Wall, 1, 1, 1, 1),
                GridBlock(BlockType.Obstacle, 4, 1, 1, 1),
            ),
        )

        val result = original.updateBlock(0, BlockType.Wall, 4, 1)

        assertNotNull(result.error)
        assertEquals(original.blocks, result.draft.blocks)
    }


    @Test
    fun addLayerCreatesAndActivatesPersistentLayer() {
        val result = draft().addLayer("Decoração")

        assertNull(result.error)
        assertEquals("layer-2", result.draft.activeLayerId)
        assertEquals("Decoração", result.draft.layers.last().name)
        assertEquals(1, result.draft.layers.last().order)
    }

    @Test
    fun blocksAreCreatedOnTheActiveLayer() {
        val layered = draft().addLayer("Detalhes").draft
        val result = layered.addSized(BlockType.Hazard, Cell(4, 4), 1, 1)

        assertNull(result.error)
        assertEquals("layer-2", result.draft.blocks.last().layerId)
    }

    @Test
    fun lockedLayerRejectsBlockCreationAndEditing() {
        val layered = draft().addLayer("Protegida").draft
        val locked = layered.updateLayer(layered.activeLayerId, locked = true).draft
        val creation = locked.addSized(BlockType.Wall, Cell(4, 4), 1, 1)
        val original = locked.copy(
            blocks = locked.blocks + GridBlock(BlockType.Obstacle, 4, 4, 1, 1, layerId = locked.activeLayerId),
        )
        val move = original.moveBlock(1, 1, 0)
        val remove = original.removeBlocks(setOf(1))

        assertNotNull(creation.error)
        assertNotNull(move.error)
        assertNotNull(remove.error)
        assertEquals(2, original.blocks.size)
    }

    @Test
    fun hiddenLayerCannotBeSelectedOrErasedButCanBeShownAgain() {
        val layered = draft().addLayer("Oculta").draft
        val withBlock = layered.addSized(BlockType.Hazard, Cell(4, 4), 1, 1).draft
        val hidden = withBlock.updateLayer("layer-2", visible = false).draft

        assertEquals(false, hidden.isVisible(hidden.blocks.last()))
        assertEquals(hidden, hidden.erase(Cell(4, 4)))
        val shown = hidden.updateLayer("layer-2", visible = true).draft
        assertEquals(true, shown.isVisible(shown.blocks.last()))
        assertEquals(1, shown.erase(Cell(4, 4)).blocks.size)
    }

    @Test
    fun serializedGridIncludesLayerVisibilityLockAndBlockAssignment() {
        val layered = draft().addLayer("Oculta").draft
        val hidden = layered.updateLayer("layer-2", visible = false, locked = true).draft
        val withBlock = hidden.copy(
            blocks = hidden.blocks + GridBlock(
                BlockType.Hazard, 4, 4, 1, 1, layerId = "layer-2",
            ),
        )
        val params = withBlock.toParams()
        val layers = params.getJSONArray("layers")
        val blocks = params.getJSONArray("blocks")

        assertEquals(false, layers.getJSONObject(1).getBoolean("visible"))
        assertEquals(true, layers.getJSONObject(1).getBoolean("locked"))
        assertEquals("layer-2", blocks.getJSONObject(1).getString("layer_id"))
    }


    @Test
    fun hiddenOrLockedPrincipalLayerProtectsStartAndGoalMarkers() {
        val base = draft()
        val locked = base.updateLayer("default", locked = true).draft
        val hidden = base.updateLayer("default", visible = false).draft

        assertNotNull(locked.setPoint(true, Cell(1, 1)).error)
        assertNotNull(hidden.setPoint(false, Cell(8, 8)).error)
        assertEquals(base.start, locked.erase(base.start!!).start)
        assertEquals(base.goal, hidden.erase(base.goal!!).goal)
    }

    @Test
    fun hiddenActiveLayerRejectsNewBlocksAndPasting() {
        val layered = draft().addLayer("Oculta").draft
        val hidden = layered.updateLayer("layer-2", visible = false).draft
        val creation = hidden.addSized(BlockType.Wall, Cell(4, 4), 1, 1)
        val paste = hidden.pasteBlocks(listOf(GridBlock(BlockType.Wall, 1, 1, 1, 1)))

        assertNotNull(creation.error)
        assertNotNull(paste.error)
        assertEquals(1, hidden.blocks.size)
    }


    @Test
    fun setPointMovesExistingStartOrGoalWithoutDuplicatingMarkers() {
        val original = draft()
        val movedStart = original.setPoint(true, Cell(1, 2))
        val movedGoal = movedStart.draft.setPoint(false, Cell(8, 7))

        assertNull(movedStart.error)
        assertNull(movedGoal.error)
        assertEquals(Cell(1, 2), movedGoal.draft.start)
        assertEquals(Cell(8, 7), movedGoal.draft.goal)
    }

    @Test
    fun movingPointRejectsOtherMarkerBlocksAndGridBoundary() {
        val original = draft()
        assertNotNull(original.setPoint(true, original.goal!!).error)
        assertNotNull(original.setPoint(true, Cell(-1, 0)).error)
        val blocked = original.copy(
            blocks = original.blocks + GridBlock(BlockType.Wall, 3, 3, 1, 1),
        )
        assertNotNull(blocked.setPoint(false, Cell(3, 3)).error)
    }

    @Test
    fun erasingSelectedPointRemovesOnlyThatMarker() {
        val original = draft()
        val erased = original.erase(original.start!!)

        assertNull(erased.start)
        assertEquals(original.goal, erased.goal)
        assertEquals(original.blocks, erased.blocks)
    }


    @Test
    fun updateBlockSupportsArbitraryFiniteAnglesAndRotatedFootprint() {
        val result = draft().updateBlock(0, BlockType.Wall, 2, 1, 45.0)

        assertNull(result.error)
        val rotated = result.draft.blocks.single()
        assertEquals(45.0, rotated.rotationDegrees, 0.0001)
        assertEquals(3, rotated.footprintWidth)
        assertEquals(3, rotated.footprintHeight)
        assertEquals(true, rotated.covers(Cell(3, 3)))
        assertEquals(false, rotated.covers(Cell(2, 4)))
    }

    @Test
    fun updateBlockRejectsAnglesOutsideTheSupportedRange() {
        val original = draft()
        val result = original.updateBlock(0, BlockType.Wall, 2, 1, 360.0)

        assertNotNull(result.error)
        assertEquals(original.blocks, result.draft.blocks)
    }

    @Test
    fun arbitraryRotationCollisionChecksUseTheActualRotatedShape() {
        val original = draft().copy(
            blocks = listOf(
                GridBlock(BlockType.Wall, 2, 2, 2, 1),
                GridBlock(BlockType.Obstacle, 2, 4, 1, 1),
            ),
        )
        val result = original.updateBlock(0, BlockType.Wall, 2, 1, 45.0)

        assertNull(result.error)
        assertEquals(45.0, result.draft.blocks.first().rotationDegrees, 0.0001)
    }
}

class ContinuousBlockOffsetEditingTest {
    @org.junit.Test fun offsetCanBeAppliedAndSerialized() {
        val draft = EditorDraft(
            name = "Offset", cols = 10, rows = 10,
            start = Cell(0, 0), goal = Cell(9, 9),
            blocks = listOf(GridBlock(BlockType.Wall, 4, 4, 1, 1)),
        )
        val result = draft.updateBlock(0, BlockType.Wall, 1, 1, offsetX = 0.25, offsetY = -0.25)
        org.junit.Assert.assertNull(result.error)
        val block = result.draft.toParams().getJSONArray("blocks").getJSONObject(0)
        org.junit.Assert.assertEquals(0.25, block.getDouble("offset_x"), 0.000001)
        org.junit.Assert.assertEquals(-0.25, block.getDouble("offset_y"), 0.000001)
    }

    @org.junit.Test fun offsetOutsideCanonicalRangeIsRejected() {
        val draft = EditorDraft(
            name = "Offset", cols = 10, rows = 10,
            start = Cell(0, 0), goal = Cell(9, 9),
            blocks = listOf(GridBlock(BlockType.Wall, 4, 4, 1, 1)),
        )
        val result = draft.updateBlock(0, BlockType.Wall, 1, 1, offsetX = 0.5)
        org.junit.Assert.assertNotNull(result.error)
        org.junit.Assert.assertEquals(0.0, result.draft.blocks.single().offsetX, 0.000001)
    }
}


class ContinuousGeometryMovementRegressionTest {
    @org.junit.Test fun movingOffsetBlockDetectsCollisionBeyondIntegerFootprint() {
        val original = EditorDraft(
            name = "Offset collision", cols = 10, rows = 10,
            start = Cell(0, 0), goal = Cell(9, 9),
            blocks = listOf(
                GridBlock(BlockType.Wall, 2, 2, 1, 1, offsetX = 0.49),
                GridBlock(BlockType.Obstacle, 3, 2, 1, 1),
            ),
        )
        val result = original.moveBlock(0, 0, 0)
        org.junit.Assert.assertNotNull(result.error)
        org.junit.Assert.assertEquals(original.blocks, result.draft.blocks)
    }

    @org.junit.Test fun movingOffsetBlockCannotCrossWorldBoundary() {
        val original = EditorDraft(
            name = "Offset boundary", cols = 10, rows = 10,
            start = Cell(5, 5), goal = Cell(9, 9),
            blocks = listOf(GridBlock(BlockType.Wall, 0, 2, 1, 1, offsetX = -0.49)),
        )
        val result = original.moveBlock(0, -1, 0)
        org.junit.Assert.assertNotNull(result.error)
        org.junit.Assert.assertEquals(original.blocks, result.draft.blocks)
    }

    @org.junit.Test fun creatingOffsetBlockRejectsIntersectionOutsideIntegerFootprint() {
        val original = EditorDraft(
            name = "Offset creation", cols = 10, rows = 10,
            start = Cell(0, 0), goal = Cell(9, 9),
            blocks = listOf(GridBlock(BlockType.Wall, 2, 2, 1, 1, offsetX = 0.49)),
        )
        val result = original.addSized(BlockType.Obstacle, Cell(3, 2), 1, 1)
        org.junit.Assert.assertNotNull(result.error)
        org.junit.Assert.assertEquals(1, result.draft.blocks.size)
    }
}


class ContinuousCanvasMovementTest {
    private fun draft() = EditorDraft(
        name = "Arraste livre", cols = 12, rows = 12,
        start = Cell(0, 0), goal = Cell(11, 11),
        blocks = listOf(
            GridBlock(BlockType.Wall, 3, 3, 1, 1),
            GridBlock(BlockType.Obstacle, 6, 3, 1, 1),
        ),
    )

    @org.junit.Test fun dragMovesSelectedBlockByFractionalCellWithoutGridSnap() {
        val result = draft().moveBlocksByOffset(setOf(0), 0.23, -0.17)
        org.junit.Assert.assertNull(result.error)
        val moved = result.draft.blocks[0]
        org.junit.Assert.assertEquals(0.23, moved.offsetX, 0.000001)
        org.junit.Assert.assertEquals(-0.17, moved.offsetY, 0.000001)
        org.junit.Assert.assertEquals(3, moved.col)
        org.junit.Assert.assertEquals(3, moved.row)
    }

    @org.junit.Test fun continuousDragNormalizesOffsetsAcrossCellBoundaries() {
        val result = draft().moveBlocksByOffset(setOf(0), 1.2, -0.8)
        org.junit.Assert.assertNull(result.error)
        val moved = result.draft.blocks[0]
        org.junit.Assert.assertEquals(4, moved.col)
        org.junit.Assert.assertEquals(2, moved.row)
        org.junit.Assert.assertEquals(0.2, moved.offsetX, 0.000001)
        org.junit.Assert.assertEquals(0.2, moved.offsetY, 0.000001)
    }

    @org.junit.Test fun continuousGroupDragPreservesRelativeOffsets() {
        val result = draft().moveBlocksByOffset(setOf(0, 1), -0.31, 0.42)
        org.junit.Assert.assertNull(result.error)
        result.draft.blocks.forEach {
            org.junit.Assert.assertEquals(-0.31, it.offsetX, 0.000001)
            org.junit.Assert.assertEquals(0.42, it.offsetY, 0.000001)
        }
    }

    @org.junit.Test fun continuousDragRejectsCollisionAndLeavesDraftUntouched() {
        val original = draft().copy(
            blocks = listOf(
                GridBlock(BlockType.Wall, 3, 3, 1, 1),
                GridBlock(BlockType.Obstacle, 4, 3, 1, 1),
            ),
        )
        val result = original.moveBlocksByOffset(setOf(0), 0.49, 0.0)
        org.junit.Assert.assertNotNull(result.error)
        org.junit.Assert.assertEquals(original.blocks, result.draft.blocks)
    }
}


class ContinuousClipboardRegressionTest {
    @org.junit.Test fun pastePreservesFractionalOffsetsAndRotation() {
        val draft = EditorDraft(
            name = "Clipboard livre", cols = 12, rows = 12,
            start = Cell(0, 0), goal = Cell(11, 11),
            blocks = emptyList(),
        )
        val copied = listOf(
            GridBlock(BlockType.Wall, 2, 2, 2, 1, 37.0, offsetX = 0.21, offsetY = -0.32),
        )
        val result = draft.pasteBlocks(copied, deltaCol = 2, deltaRow = 1)
        org.junit.Assert.assertNull(result.error)
        val pasted = result.draft.blocks.single()
        org.junit.Assert.assertEquals(37.0, pasted.rotationDegrees, 0.000001)
        org.junit.Assert.assertEquals(0.21, pasted.offsetX, 0.000001)
        org.junit.Assert.assertEquals(-0.32, pasted.offsetY, 0.000001)
        org.junit.Assert.assertEquals(4, pasted.col)
        org.junit.Assert.assertEquals(3, pasted.row)
    }
}


class PersistedGridDraftRoundTripTest {
    @org.junit.Test fun restoreKeepsLayersActiveLayerRotationAndOffsets() {
        val original = EditorDraft(
            name = "Fase editável", cols = 20, rows = 15,
            start = Cell(1, 2), goal = Cell(18, 12),
            blocks = listOf(
                GridBlock(BlockType.Wall, 4, 5, 3, 1, 37.5, "details", 0.21, -0.32),
                GridBlock(BlockType.Hazard, 10, 7, 2, 3, 0.0, "default", -0.15, 0.12),
            ),
            layers = listOf(
                EditorLayer("default", "Principal", 0, true, false),
                EditorLayer("details", "Detalhes", 1, false, true),
            ),
            activeLayerId = "details",
            phaseId = "fase-editavel",
            overwriteExisting = true,
        )
        val restored = EditorDraft.fromParams(original.toParams())
        org.junit.Assert.assertEquals(original, restored)
    }

    @org.junit.Test fun restoredDraftCanBeSerializedAsAnExplicitOverwrite() {
        val original = EditorDraft(
            name = "Fase", cols = 10, rows = 10,
            start = Cell(0, 0), goal = Cell(9, 9),
            phaseId = "fase-original", overwriteExisting = true,
        )
        val restored = EditorDraft.fromParams(original.toParams())
        val params = restored.toParams()
        org.junit.Assert.assertEquals("fase-original", params.getString("phase_id"))
        org.junit.Assert.assertTrue(params.getBoolean("overwrite"))
    }
}


class SavedPhaseEditorMetadataParsingTest {
    @org.junit.Test fun phaseDocumentRestoresCanonicalGridMetadata() {
        val source = EditorDraft(
            name = "Persistida", cols = 10, rows = 10,
            start = Cell(0, 1), goal = Cell(9, 8),
            blocks = listOf(GridBlock(BlockType.Hazard, 3, 4, 2, 3, offsetX = 0.2, offsetY = -0.3)),
            phaseId = "persistida", overwriteExisting = true,
        )
        val payload = org.json.JSONObject()
            .put("phase_id", "persistida")
            .put("metadata", org.json.JSONObject().put("grid_editor", source.toParams()))
        val result = org.json.JSONObject().put(
            "document",
            org.json.JSONObject().put("payload", payload).toString(),
        )
        val restored = com.neurallinkgame.app.parsePhaseDraft(result)
        org.junit.Assert.assertEquals(source, restored)
    }
}


class ElementCatalogParsingTest {
    @org.junit.Test fun parseCatalogPreservesCategoriesAndPropertyContracts() {
        val result = org.json.JSONObject().put(
            "elements",
            org.json.JSONArray().put(
                org.json.JSONObject()
                    .put("entity_type", "teleporter")
                    .put("label", "Teletransportador")
                    .put("category", "interactions")
                    .put("shape", "circle")
                    .put("preview_color", "#8b68bd")
                    .put("supports_rotation", false)
                    .put("properties", org.json.JSONArray().put(
                        org.json.JSONObject()
                            .put("key", "target_entity_id")
                            .put("value_type", "string")
                            .put("required", true)
                            .put("has_default", false)
                            .put("minimum", org.json.JSONObject.NULL)
                            .put("choices", org.json.JSONArray()),
                    ).put(
                        org.json.JSONObject()
                            .put("key", "cooldown_steps")
                            .put("value_type", "integer")
                            .put("required", false)
                            .put("has_default", true)
                            .put("default", 1)
                            .put("minimum", 0)
                            .put("choices", org.json.JSONArray()),
                    )),
            ),
        )
        val parsed = com.neurallinkgame.app.parseElementCatalog(result).single()
        org.junit.Assert.assertEquals("teleporter", parsed.entityType)
        org.junit.Assert.assertEquals("interactions", parsed.category)
        org.junit.Assert.assertFalse(parsed.supportsRotation)
        org.junit.Assert.assertTrue(parsed.properties.first().required)
        org.junit.Assert.assertEquals("1", parsed.properties.last().defaultJson)
        org.junit.Assert.assertEquals(0.0, parsed.properties.last().minimum!!, 0.0)
    }
}


class BasicCatalogGeometryTest {
    private fun draft() = EditorDraft(
        name = "Camadas de cenário", cols = 10, rows = 10,
        start = Cell(0, 0), goal = Cell(9, 9),
    )

    @org.junit.Test fun floorAndPathCanShareCellsWithSolidObjects() {
        val floor = draft().addBlock(BlockType.Floor, Cell(3, 3), Cell(5, 5))
        org.junit.Assert.assertNull(floor.error)
        val path = floor.draft.addBlock(BlockType.Path, Cell(3, 3), Cell(5, 3))
        org.junit.Assert.assertNull(path.error)
        val wall = path.draft.addBlock(BlockType.Wall, Cell(4, 4), Cell(4, 4))
        org.junit.Assert.assertNull(wall.error)
        org.junit.Assert.assertEquals(3, wall.draft.blocks.size)
    }

    @org.junit.Test fun platformRemainsSolidAndRejectsOverlapWithWall() {
        val platform = draft().addBlock(BlockType.Platform, Cell(3, 3), Cell(5, 3))
        org.junit.Assert.assertNull(platform.error)
        val wall = platform.draft.addBlock(BlockType.Wall, Cell(4, 3), Cell(4, 3))
        org.junit.Assert.assertNotNull(wall.error)
        org.junit.Assert.assertEquals(1, wall.draft.blocks.size)
    }

    @org.junit.Test fun floorMayCoverStartAndGoalBecauseItDoesNotBlockMovement() {
        val result = draft().addBlock(BlockType.Floor, Cell(0, 0), Cell(9, 9))
        org.junit.Assert.assertNull(result.error)
        org.junit.Assert.assertEquals(1, result.draft.blocks.size)
    }
}


class CircularElementGeometryTest {
    @org.junit.Test fun circleHitTestingUsesCatalogRadiusInsteadOfItsBoundingSquare() {
        val trap = GridBlock(BlockType.Trap, 4, 4, 1, 1)
        val damage = GridBlock(BlockType.Hazard, 4, 4, 1, 1)
        val safe = GridBlock(BlockType.SafeZone, 4, 4, 1, 1)
        org.junit.Assert.assertEquals(0.5, trap.radius, 0.000001)
        org.junit.Assert.assertEquals(0.75, damage.radius, 0.000001)
        org.junit.Assert.assertEquals(0.75, safe.radius, 0.000001)
        org.junit.Assert.assertFalse(trap.covers(Cell(5, 4)))
        org.junit.Assert.assertTrue(damage.covers(Cell(5, 4)))
        org.junit.Assert.assertTrue(safe.covers(Cell(5, 4)))
        org.junit.Assert.assertFalse(damage.covers(Cell(6, 4)))
    }

    @org.junit.Test fun circularElementsAreRejectedWhenTheirRadiusExceedsWorldBounds() {
        val draft = EditorDraft(
            name = "Limite circular", cols = 10, rows = 10,
            start = Cell(5, 5), goal = Cell(9, 9),
        )
        val result = draft.addBlock(BlockType.SafeZone, Cell(0, 0), Cell(0, 0))
        org.junit.Assert.assertNotNull(result.error)
        org.junit.Assert.assertTrue(result.draft.blocks.isEmpty())
    }

    @org.junit.Test fun circularElementsDoNotExposeRotationSemantics() {
        val draft = EditorDraft(
            name = "Círculo", cols = 10, rows = 10,
            start = Cell(0, 0), goal = Cell(9, 9),
            blocks = listOf(GridBlock(BlockType.Trap, 4, 4, 1, 1)),
        )
        org.junit.Assert.assertNotNull(draft.rotateBlock(0).error)
        val updated = draft.updateBlock(0, BlockType.SafeZone, 1, 1, 90.0)
        org.junit.Assert.assertNull(updated.error)
        org.junit.Assert.assertEquals(0.0, updated.draft.blocks.single().rotationDegrees, 0.000001)
    }
}


class InteractiveElementDraftPersistenceTest {
    @org.junit.Test fun keyDoorTeleporterAndCratePropertiesSurviveDraftRoundTrip() {
        val source = EditorDraft(
            name = "Interações", cols = 20, rows = 20,
            start = Cell(0, 0), goal = Cell(19, 19),
            blocks = listOf(
                GridBlock(BlockType.Key, 2, 2, 1, 1, keyId = "cofre"),
                GridBlock(BlockType.Door, 5, 2, 1, 2, keyId = "cofre", doorOpen = false),
                GridBlock(BlockType.Teleporter, 8, 2, 1, 1, dangerous = true, cooldownSteps = 3),
                GridBlock(BlockType.Teleporter, 15, 15, 1, 1),
                GridBlock(BlockType.Crate, 10, 10, 1, 1, autoPickup = true, maximumImpulse = 7.5),
            ),
        )
        val restored = EditorDraft.fromParams(source.toParams())
        org.junit.Assert.assertEquals(source, restored)
    }

    @org.junit.Test fun keyAndTeleporterAreCircularButDoorAndCrateRemainSolid() {
        org.junit.Assert.assertTrue(GridBlock(BlockType.Key, 2, 2, 1, 1).type.circular)
        org.junit.Assert.assertTrue(GridBlock(BlockType.Teleporter, 4, 4, 1, 1).type.circular)
        org.junit.Assert.assertTrue(BlockType.Door.blocksPath)
        org.junit.Assert.assertTrue(BlockType.Crate.blocksPath)
    }

    @org.junit.Test fun keyAndTeleporterUseCatalogRadiiAndKeyTypeGetsDefaultId() {
        org.junit.Assert.assertEquals(0.2, GridBlock(BlockType.Key, 2, 2, 1, 1).radius, 0.000001)
        org.junit.Assert.assertEquals(0.4, GridBlock(BlockType.Teleporter, 4, 4, 1, 1).radius, 0.000001)
        val base = EditorDraft(
            name = "Conversão", cols = 10, rows = 10,
            start = Cell(0, 0), goal = Cell(9, 9),
            blocks = listOf(GridBlock(BlockType.Wall, 4, 4, 1, 1)),
        )
        val converted = base.updateBlock(0, BlockType.Key, 1, 1)
        org.junit.Assert.assertNull(converted.error)
        org.junit.Assert.assertEquals("main-key", converted.draft.blocks.single().keyId)
    }

}


class NonBlockingInteractionPlacementTest {
    @org.junit.Test fun startAndGoalCanShareCellsWithKeysAndTeleporters() {
        val draft = EditorDraft(name = "Marcadores", cols = 10, rows = 10)
            .addBlock(BlockType.Key, Cell(0, 0), Cell(0, 0)).draft
            .addBlock(BlockType.Teleporter, Cell(9, 9), Cell(9, 9)).draft
        val start = draft.setPoint(true, Cell(0, 0))
        org.junit.Assert.assertNull(start.error)
        val goal = start.draft.setPoint(false, Cell(9, 9))
        org.junit.Assert.assertNull(goal.error)
    }
}


class EditorDraftTeleporterPairTest {
    @Test
    fun teleporterPairIdSurvivesDraftSerialization() {
        val original = EditorDraft(name = "Portais", cols = 10, rows = 10,
            start = Cell(0, 0), goal = Cell(9, 9),
            blocks = listOf(GridBlock(BlockType.Teleporter, 2, 2, 1, 1, teleporterPairId = "portal-a")))
        val restored = EditorDraft.fromParams(original.toParams())
        assertEquals("portal-a", restored.blocks.single().teleporterPairId)
    }
}


class EditorDraftKeyDoorReadinessTest {
    private fun base(blocks: List<GridBlock>) = EditorDraft(
        name = "Chave e porta", cols = 10, rows = 10,
        start = Cell(0, 0), goal = Cell(9, 9), blocks = blocks,
    )

    @Test fun readinessRejectsDoorWithoutMatchingKey() {
        val draft = base(listOf(GridBlock(BlockType.Door, 5, 2, 1, 2, keyId = "vault")))
        org.junit.Assert.assertTrue(draft.readinessIssues().any { it.message.contains("chave", ignoreCase = true) })
    }

    @Test fun readinessRejectsKeyWithoutMatchingDoor() {
        val draft = base(listOf(GridBlock(BlockType.Key, 2, 2, 1, 1, keyId = "vault")))
        org.junit.Assert.assertTrue(draft.readinessIssues().any { it.message.contains("porta", ignoreCase = true) })
    }

    @Test fun readinessRejectsDuplicateMatchingKeys() {
        val draft = base(listOf(
            GridBlock(BlockType.Key, 2, 2, 1, 1, keyId = "vault"),
            GridBlock(BlockType.Key, 3, 2, 1, 1, keyId = "vault"),
            GridBlock(BlockType.Door, 5, 2, 1, 2, keyId = "vault"),
        ))
        org.junit.Assert.assertTrue(draft.readinessIssues().isNotEmpty())
    }

    @Test fun readinessAcceptsExactlyOneMatchingPair() {
        val draft = base(listOf(
            GridBlock(BlockType.Key, 2, 2, 1, 1, keyId = "vault"),
            GridBlock(BlockType.Door, 5, 2, 1, 2, keyId = "vault"),
        ))
        org.junit.Assert.assertTrue(draft.readinessIssues().isEmpty())
    }
}

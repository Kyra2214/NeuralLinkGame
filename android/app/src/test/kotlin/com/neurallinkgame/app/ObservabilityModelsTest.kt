package com.neurallinkgame.app

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** Parsers das consultas de observabilidade (F19); JSON no formato devolvido pelo núcleo Python. */
class ObservabilityModelsTest {
    @Test
    fun neuralActivityKeepsLayersAndSummary() {
        val result = parseNeuralActivity(JSONObject("""
            {"member_id":"m1","generation":2,"total_in_window":3,"returned":1,"truncated":true,
             "layer_summary":[{"layer":0,"samples":4,"mean_absolute_activation":0.5,"maximum_absolute_activation":1.0}],
             "traces":[{"tick":1,"inputs":[0.1,0.5],"outputs":[0.25,-0.25],
               "pre_activations":[[0.2,-0.2],[0.4,-0.4]],"activations":[[0.5,-0.5],[0.25,-0.25]]}]}
        """))
        assertEquals("m1", result.memberId)
        assertEquals(2, result.generation)
        assertTrue(result.truncated)
        assertEquals(1, result.layerSummary.size)
        assertEquals(0.5, result.layerSummary[0].meanAbsoluteActivation, 1e-9)
        assertEquals(2, result.ticks[0].activations.size)
        assertEquals(-0.25f, result.ticks[0].outputs[1], 1e-6f)
    }

    @Test
    fun observationsParseWindowAndValues() {
        val result = parseEpisodeObservations(JSONObject("""
            {"member_id":"m1","generation":0,"observation_size":2,"total_in_window":3,"returned":2,
             "truncated":true,"observations":[{"tick":2,"values":[0.2,0.5]},{"tick":3,"values":[0.3,0.5]}]}
        """))
        assertEquals(2, result.observationSize)
        assertEquals(listOf(2, 3), result.observations.map { it.tick })
        assertEquals(0.3f, result.observations[1].values[0], 1e-6f)
    }

    @Test
    fun weightChangesParseRows() {
        val rows = parseWeightChanges(JSONObject("""
            {"experiment_id":"e","generations":[{"generation":0,"offspring_pairs":2,
             "mean_changed_parameters":3.0,"mean_absolute_delta":0.03,"maximum_absolute_delta":0.09,"deltas":[]}]}
        """))
        assertEquals(1, rows.size)
        assertEquals(2, rows[0].offspringPairs)
        assertEquals(0.09, rows[0].maximumAbsoluteDelta, 1e-9)
    }

    @Test
    fun provenanceAcceptsNullFields() {
        val result = parseProvenance(JSONObject("""
            {"experiment_id":"e","name":"Obs","status":null,"code_version":"0.1.0","knowledge_version":null,
             "generations":[{"generation":0,"code_version":"0.1.0","knowledge_versions":["kv-1"],"seed":null}]}
        """))
        assertEquals("Obs", result.name)
        assertNull(result.status)
        assertNull(result.knowledgeVersion)
        assertEquals(listOf("kv-1"), result.generations[0].knowledgeVersions)
        assertNull(result.generations[0].seed)
    }

    @Test
    fun replaySpecAndOutcome() {
        val spec = parseReplaySpec(JSONObject("""
            {"episode_id":"ep","seed":7,"phase_id":"fase-a","phase_revision":"1","phase_sha256":"abc",
             "action_count":3,"replayable":false,"reasons":["ticks ausentes"]}
        """))
        assertFalse(spec.replayable)
        assertEquals(7, spec.seed)
        assertEquals(listOf("ticks ausentes"), spec.reasons)

        val outcome = parseReplayOutcome(JSONObject("""
            {"spec":{"episode_id":"ep","seed":7,"phase_id":"fase-a","phase_revision":"1","phase_sha256":null,
              "action_count":3,"replayable":true,"reasons":[]},
             "replay":{"replay_status":"completed","replay_score":12.0,"replay_final_tick":3,"trajectory_matches":null}}
        """))
        assertEquals("completed", outcome.status)
        assertEquals(3, outcome.finalTick)
        assertNull(outcome.trajectoryMatches)
        assertNull(outcome.spec.phaseSha256)
    }

    @Test
    fun generationMembersAcceptsMissingScoreAndEmptyExperiment() {
        val result = parseGenerationMembers(JSONObject("""
            {"experiment_id":"e","generation":3,"members":[
              {"member_id":"m1","status":"completed","reason":null,"score":12.5,"actions":9,"observations":9,"network_trace_count":9},
              {"member_id":"m2","status":null,"reason":null,"score":null,"actions":0,"observations":0,"network_trace_count":0}]}
        """))
        assertEquals(3, result.generation)
        assertEquals(12.5, result.members[0].score!!, 1e-9)
        assertNull(result.members[1].score)
        assertNull(result.members[1].status)

        val empty = parseGenerationMembers(JSONObject("""{"experiment_id":"e","generation":null,"members":[]}"""))
        assertNull(empty.generation)
        assertTrue(empty.members.isEmpty())
    }

    private val comparisonJson = """
        {"experiments":[
         {"experiment_id":"a","name":"A","latest_generation":1,"best_score":12.5,"completion_rate":0.25,
          "metadata":{"name":"A","notes":"x","population":{"population_id":"p1","generation":0,"size":8},
                      "network":{"hidden_layers":[8,4]},"evolution":{"selection_policy":{"elite_count":1}}},
          "history":{"generations":[0,1],"best_score":[1.0,12.5],"mean_score":[0.5,3.0],"completion_rate":[0.0,0.25],
                     "survival_rate":[0.5,0.5],"diversity":[0.1,0.2],"new_discoveries":[1,2],"known_discoveries":[0,1]}},
         {"experiment_id":"b","name":"B","latest_generation":null,"best_score":null,"completion_rate":null,
          "metadata":{"name":"B","notes":"y","population":{"population_id":"p2","generation":0,"size":8},
                      "network":{"hidden_layers":[8,6]},"evolution":{"selection_policy":{"elite_count":1}},"chat_decision":true},
          "history":{"generations":[],"best_score":[],"mean_score":[],"completion_rate":[],
                     "survival_rate":[],"diversity":[],"new_discoveries":[],"known_discoveries":[]}}]}
    """

    @Test
    fun comparisonParsesLatestResultAndHistory() {
        val comparison = parseExperimentComparison(JSONObject(comparisonJson))
        assertEquals(listOf("a", "b"), comparison.experiments.map { it.experimentId })
        assertEquals(1, comparison.experiments[0].latestGeneration)
        assertEquals(12.5, comparison.experiments[0].bestScore!!, 1e-9)
        assertEquals(listOf(1.0f, 12.5f), comparison.experiments[0].history.bestScore)
        assertNull(comparison.experiments[1].latestGeneration)
        assertNull(comparison.experiments[1].bestScore)
        assertTrue(comparison.experiments[1].history.isEmpty)
    }

    @Test
    fun flattenSettingsJoinsNestedKeysWithDots() {
        val flat = flattenSettings(JSONObject("""{"a":{"b":1,"c":[1,2]},"d":"x"}"""))
        assertEquals("1", flat["a.b"])
        assertEquals("[1,2]", flat["a.c"])
        assertEquals("x", flat["d"])
    }

    @Test
    fun settingDifferencesKeepOnlyConfigurationThatDiffers() {
        val differences = settingDifferences(parseExperimentComparison(JSONObject(comparisonJson)))
        val keys = differences.map { it.key }
        assertEquals(listOf("chat_decision", "network.hidden_layers"), keys)
        val layers = differences.first { it.key == "network.hidden_layers" }
        assertEquals(listOf<String?>("[8,4]", "[8,6]"), layers.values)
        // Ausente em um dos experimentos conta como diferença; identificação e valores iguais ficam de fora.
        assertEquals(listOf<String?>(null, "true"), differences.first { it.key == "chat_decision" }.values)
        assertFalse(keys.any { it == "name" || it == "notes" || it.startsWith("population.population_id") })
        assertFalse("population.size" in keys)
    }

    @Test
    fun observationsParseSensorLayoutAndLabelValues() {
        val result = parseEpisodeObservations(JSONObject("""
            {"member_id":"m1","generation":0,"observation_size":3,"total_in_window":1,"returned":1,"truncated":false,
             "sensor_layout":[{"name":"goal_vector","start":0,"output_size":2},{"name":"contact","start":2,"output_size":1}],
             "observations":[{"tick":1,"values":[0.1,0.2,1.0]}]}
        """))
        val blocks = labelledObservation(result.sensorLayout, result.observations[0].values)!!
        assertEquals(listOf("goal_vector", "contact"), blocks.map { it.first })
        assertEquals(listOf(0.1f, 0.2f), blocks[0].second)
        assertEquals(listOf(1.0f), blocks[1].second)
    }

    @Test
    fun missingOrMismatchedLayoutDoesNotInventLabels() {
        val old = parseEpisodeObservations(JSONObject("""
            {"member_id":"m1","generation":0,"observation_size":1,"total_in_window":0,"returned":0,
             "truncated":false,"sensor_layout":null,"observations":[]}
        """))
        assertNull(old.sensorLayout)
        assertNull(labelledObservation(null, listOf(1f)))
        assertNull(labelledObservation(listOf(SensorBlock("x", 0, 3)), listOf(1f)))
    }

    @Test
    fun trajectoryParsesPointsBoundsAndOutcome() {
        val result = parseTrajectory(JSONObject("""
            {"member_id":"m1","generation":0,"total_in_window":4,"returned":2,"truncated":true,"outcome":"success",
             "bounds":{"min_x":0.0,"max_x":10.0,"min_y":0.0,"max_y":5.0},
             "points":[{"tick":0,"x":0.0,"y":0.0},{"tick":3,"x":10.0,"y":5.0}]}
        """))
        assertEquals("success", result.outcome)
        assertTrue(result.truncated)
        assertEquals(2, result.points.size)
        assertEquals(10.0, result.bounds!!.maxX, 1e-9)
        assertNull(parseTrajectory(JSONObject("""
            {"member_id":"m","generation":0,"bounds":null,"points":[]}
        """)).bounds)
    }

    @Test
    fun projectTrajectoryKeepsAspectRatioAndCentres() {
        val bounds = TrajectoryBounds(0.0, 10.0, 0.0, 5.0)
        val points = listOf(TrajectoryPoint(0, 0.0, 0.0), TrajectoryPoint(1, 10.0, 5.0))
        val projected = projectTrajectory(points, bounds, width = 116f, height = 116f, margin = 8f)
        // Escala 10 px por unidade (100 px de largura útil); o eixo menor fica centrado na vertical.
        assertEquals(8f, projected[0].first, 1e-4f)
        assertEquals(108f, projected[1].first, 1e-4f)
        assertEquals(33f, projected[0].second, 1e-4f)
        assertEquals(83f, projected[1].second, 1e-4f)
        assertTrue(projectTrajectory(emptyList(), bounds, 100f, 100f).isEmpty())
        assertTrue(projectTrajectory(points, null, 100f, 100f).isEmpty())
    }
}

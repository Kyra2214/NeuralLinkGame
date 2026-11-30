package com.neurallinkgame.app

/** Velocidades da visão ao vivo: quantas rodadas por chamada ao núcleo e o intervalo entre quadros. */
enum class LiveSpeed(val label: String, val ticks: Int, val delayMs: Long) {
    Slow("Lento", 1, 450),
    Normal("1 rodada", 1, 120),
    Fast("×5", 5, 60),
    Turbo("×25", 25, 30),
}

/** Linha do chat com identificador local (a numeração do núcleo recomeça a cada geração). */
data class ChatEntry(val id: Long, val line: ChatLine)

/**
 * Desenho acumulado da geração ao vivo: trilhas, células já pisadas e entidades já encontradas.
 *
 * É mutável de propósito (centenas de pontos por quadro); a interface se atualiza pelo `version`
 * de [LiveUi]. Fica só no lado da interface: o núcleo envia apenas o trecho novo de cada quadro.
 */
class LiveWorld(val preview: PhasePreview) {
    val trails = HashMap<String, ArrayList<Pt>>()

    /** Entradas por célula (chave = coluna e linha empacotadas); soma de todos os indivíduos. */
    val visits = HashMap<Long, Int>()

    /** Índices (em `preview.entities`) das entidades que algum indivíduo chegou perto o bastante para ver. */
    val revealed = HashSet<Int>()

    private val hidden = ArrayList<Int>()
    private val lastCell = HashMap<String, Long>()

    init { reset() }

    fun reset() {
        trails.clear(); visits.clear(); revealed.clear(); hidden.clear(); lastCell.clear()
        preview.entities.forEachIndexed { index, entity ->
            if (entity.type == "start") revealed.add(index) else hidden.add(index)
        }
    }

    fun apply(frame: LiveFrame) {
        if (frame.full) { trails.clear(); visits.clear(); lastCell.clear() }
        frame.trails.forEach { (id, points) ->
            val list = trails.getOrPut(id) { ArrayList() }
            points.forEach { point ->
                list.add(point)
                markCell(id, point)
                reveal(point)
            }
            if (list.size > MAX_TRAIL) list.subList(0, list.size - MAX_TRAIL).clear()
        }
        frame.members.forEach { reveal(Pt(it.x, it.y)) }
    }

    private fun markCell(memberId: String, point: Pt) {
        val key = cellKey(point)
        if (lastCell[memberId] == key) return
        lastCell[memberId] = key
        visits[key] = (visits[key] ?: 0) + 1
    }

    private fun reveal(point: Pt) {
        if (hidden.isEmpty()) return
        val limit = REVEAL_RADIUS * REVEAL_RADIUS
        val iterator = hidden.iterator()
        while (iterator.hasNext()) {
            val index = iterator.next()
            val entity = preview.entities[index]
            val dx = entity.x - point.x
            val dy = entity.y - point.y
            if (dx * dx + dy * dy <= limit) {
                revealed.add(index)
                iterator.remove()
            }
        }
    }

    companion object {
        const val MAX_TRAIL = 2500

        /** Alcance (em quadrados da grade) em que um indivíduo "enxerga" uma entidade. */
        const val REVEAL_RADIUS = 4f

        fun cellKey(point: Pt): Long {
            val col = kotlin.math.floor(point.x).toInt().coerceAtLeast(0)
            val row = kotlin.math.floor(point.y).toInt().coerceAtLeast(0)
            return (col.toLong() shl 32) or row.toLong()
        }

        fun cellColumn(key: Long): Int = (key shr 32).toInt()
        fun cellRow(key: Long): Int = (key and 0xFFFFFFFFL).toInt()
    }
}

/** Estado da tela ao vivo; `null` no [UiState] quando ela está fechada. */
data class LiveUi(
    val experimentId: String,
    val name: String,
    val world: LiveWorld? = null,
    /** Muda a cada quadro aplicado em [world] e força o redesenho do mapa. */
    val version: Int = 0,
    val members: List<LiveMember> = emptyList(),
    val generation: Int = 0,
    val tick: Int = 0,
    val totals: LiveTotals = LiveTotals(0, 0, 0),
    val chat: List<ChatEntry> = emptyList(),
    val playing: Boolean = false,
    /** Uma chamada ao núcleo está em andamento. */
    val loading: Boolean = true,
    val speed: LiveSpeed = LiveSpeed.Normal,
    /** Automático: ao fim de cada geração começa a próxima sozinho, sem parar. */
    val auto: Boolean = true,
    /** Mostra o mapa inteiro em vez de só o que os indivíduos já encontraram. */
    val showAll: Boolean = false,
    /** Exibe ou oculta a camada visual das células já percorridas, sem alterar a simulação. */
    val showExplored: Boolean = true,
    /** Resultado da geração que acabou de terminar (a tela oferece a próxima). */
    val finishedCycle: CycleSummary? = null,
)

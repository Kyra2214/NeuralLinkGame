"""Gera um observatório HTML do mapa espacial global a partir do SQLite do experimento.

O arquivo é somente leitura: não altera bancos, memórias individuais ou dados do experimento.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from collections import defaultdict
from pathlib import Path
from typing import Any

from neural_link_game.engine.recording import load_episode_record


def load_map(database: Path, map_id: str | None) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
    uri = f"file:{database.resolve().as_posix()}?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    connection.row_factory = sqlite3.Row
    try:
        tables = {
            row["name"] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        if "cell_observations" not in tables:
            raise SystemExit(f"Banco sem tabela cell_observations: {database}")
        available = [
            row[0] for row in connection.execute(
                "SELECT DISTINCT map_id FROM cell_observations ORDER BY map_id"
            )
        ]
        if not available:
            raise SystemExit("Nenhuma célula espacial registrada nesse banco.")
        if map_id is None:
            if len(available) != 1:
                choices = "\n".join(f"  - {item}" for item in available)
                raise SystemExit(
                    "O banco contém mais de um mapa. Informe --map-id.\n" + choices
                )
            map_id = available[0]
        if map_id not in available:
            raise SystemExit(
                f"Mapa {map_id!r} não encontrado. Mapas disponíveis: {', '.join(available)}"
            )

        rows = connection.execute(
            """
            SELECT observation_id, cell_x, cell_y, individual_id, generation,
                   episode_id, tick, observed_at
            FROM cell_observations
            WHERE map_id=? AND layer_id='default'
              AND attribute_key='observed' AND value_json='true'
            ORDER BY observation_id
            """,
            (map_id,),
        ).fetchall()
        if not rows:
            raise SystemExit(f"O mapa {map_id!r} não possui células marcadas como observadas.")

        cells: dict[tuple[int, int], dict[str, Any]] = {}
        paths: dict[tuple[str, str], list[list[int]]] = defaultdict(list)
        latest: dict[tuple[str, str], dict[str, Any]] = {}
        for row in rows:
            x, y = int(row["cell_x"]), int(row["cell_y"])
            individual = str(row["individual_id"])
            generation = int(row["generation"])
            episode = str(row["episode_id"])
            key = (x, y)
            cell = cells.setdefault(key, {
                "x": x, "y": y, "first_individual": individual,
                "first_generation": generation, "first_tick": int(row["tick"]),
                "first_observation_id": int(row["observation_id"]),
                "visits": 0, "individuals": set(), "generations": set(),
            })
            cell["visits"] += 1
            cell["individuals"].add(individual)
            cell["generations"].add(generation)
            path_key = (individual, episode)
            point = [x, y]
            if not paths[path_key] or paths[path_key][-1] != point:
                paths[path_key].append(point)
            latest[path_key] = {
                "individual_id": individual, "generation": generation,
                "episode_id": episode, "x": x, "y": y,
                "tick": int(row["tick"]),
            }

        normalized_cells = []
        for cell in cells.values():
            cell["individuals"] = sorted(cell["individuals"])
            cell["generations"] = sorted(cell["generations"])
            normalized_cells.append(cell)
        normalized_paths = [
            {"individual_id": individual, "episode_id": episode, "points": points}
            for (individual, episode), points in paths.items()
        ]
        positions = list(latest.values())
        return map_id, normalized_cells, normalized_paths + [{"_positions": positions}]
    finally:
        connection.close()


def load_life_history(database: Path) -> list[dict[str, Any]]:
    """Carrega registros completos de vida em SQLite somente leitura."""
    uri = f"file:{database.resolve().as_posix()}?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    connection.row_factory = sqlite3.Row
    try:
        tables = {
            row["name"] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        if "individual_episodes" not in tables:
            raise SystemExit(
                f"Banco sem tabela individual_episodes: {database}"
            )
        rows = connection.execute(
            """
            SELECT episode_id, individual_id, generation, phase_id,
                   phase_revision, outcome, score, final_tick, metrics_json,
                   record_json, recorded_at
            FROM individual_episodes
            ORDER BY generation, recorded_at, episode_id
            """
        ).fetchall()
        lives: list[dict[str, Any]] = []
        for row in rows:
            try:
                # Leitura com a política do módulo 16: o registro é lido
                # pela visão redigida — arquivos legados (versão 1, sem
                # redação na origem) têm os eventos redigidos aqui e o
                # payload marcado como legado, então o HTML do observatório
                # nunca publica o segredo de um arquivo antigo. O banco
                # continua somente leitura e não é alterado.
                record = load_episode_record(row["record_json"])
                metadata = record.get("metadata") or {}
                lives.append({
                    "episode_id": row["episode_id"],
                    "individual_id": row["individual_id"],
                    "generation": int(row["generation"]),
                    "phase_id": row["phase_id"],
                    "phase_revision": row["phase_revision"],
                    "outcome": row["outcome"],
                    "score": int(row["score"]),
                    "final_tick": int(row["final_tick"]),
                    "metrics": json.loads(row["metrics_json"]),
                    "recorded_at": float(row["recorded_at"]),
                    "metadata": metadata,
                    "events": record.get("events") or [],
                    "observations": record.get("observations") or [],
                    "actions": record.get("actions") or [],
                    "network_traces": record.get("network_traces") or [],
                    "individual_state": record.get("individual_state") or {},
                })
            except (TypeError, ValueError, json.JSONDecodeError) as exc:
                raise SystemExit(
                    f"Registro de vida inválido no episódio {row['episode_id']}: {exc}"
                ) from exc
        return lives
    finally:
        connection.close()


def render_html(
    map_id: str, cells: list[dict[str, Any]], paths_and_positions: list[dict[str, Any]],
    width: int, height: int, lives: list[dict[str, Any]] | None = None,
) -> str:
    positions = paths_and_positions[-1].get("_positions", [])
    lives = lives or []
    paths = paths_and_positions[:-1]
    individuals = sorted({item["individual_id"] for item in positions})
    payload = json.dumps(
        {"map_id": map_id, "cells": cells, "paths": paths,
         "positions": positions, "individuals": individuals, "lives": lives,
         "width": width, "height": height},
        ensure_ascii=False, separators=(",", ":"),
    ).replace("</", "<\\/")
    return """<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>NeuralLinkGame | Observatório de vidas</title>
<style>
:root{color-scheme:dark;font-family:system-ui,sans-serif;background:#10151d;color:#e8edf5}
body{margin:0;padding:18px}.head{display:flex;gap:18px;align-items:center;flex-wrap:wrap}
h1{font-size:1.25rem;margin:0}.muted{color:#9eacbf;font-size:.88rem}
.life-list{display:grid;gap:10px}.life{border:1px solid #34465b;border-radius:9px;padding:10px}
.life summary{cursor:pointer;font-weight:650}.life-meta{color:#9eacbf;font-size:.84rem;margin:6px 0}
.timeline{display:grid;gap:5px;margin-top:10px}.entry{display:grid;grid-template-columns:70px 130px 1fr;gap:8px;padding:6px;border-top:1px solid #2b3a4c;font-size:.85rem}
.entry pre{white-space:pre-wrap;overflow-wrap:anywhere;margin:0;color:#cbd7e6;font:inherit}
.pill{display:inline-block;border:1px solid #40536a;border-radius:20px;padding:2px 8px;margin:2px;font-size:.78rem}
.panel{background:#192331;border:1px solid #2b3a4c;border-radius:12px;padding:12px;margin:12px 0}
.controls{display:flex;gap:14px;align-items:center;flex-wrap:wrap}
select,input,button{background:#111a25;color:#e8edf5;border:1px solid #40536a;border-radius:7px;padding:7px}
.stats{display:flex;gap:18px;flex-wrap:wrap}.stat strong{font-size:1.2rem;display:block}
canvas{width:100%;height:min(68vh,680px);display:block;background:#0b1119;border-radius:8px;image-rendering:pixelated}
.legend{display:flex;gap:16px;flex-wrap:wrap;font-size:.85rem;color:#b7c3d2}
.dot{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px}
</style></head><body>
<div class="head"><h1>🧠 NeuralLinkGame · Observatório espacial</h1>
<span class="muted" id="mapid"></span></div>
<div class="panel stats">
<div class="stat"><strong id="total">0</strong><span class="muted">células globais marcadas</span></div>
<div class="stat"><strong id="visits">0</strong><span class="muted">registros de passagem</span></div>
<div class="stat"><strong id="members">0</strong><span class="muted">indivíduos observados</span></div>
<div class="stat"><strong id="generations">0</strong><span class="muted">gerações presentes</span></div>
</div>
<div class="panel controls">
<label>Indivíduo <select id="individual"><option value="">População inteira</option></select></label>
<label><input id="showPaths" type="checkbox" checked> trajetórias registradas</label>
<label><input id="showPositions" type="checkbox" checked> última posição por vida</label>
<label><input id="showGrid" type="checkbox"> grade</label>
<span class="muted">Célula colorida = descoberta/visita registrada no mapa global.</span>
</div>
<div class="panel"><canvas id="map"></canvas></div>
<div class="panel legend">
<span><i class="dot" style="background:#58d68d"></i>célula marcada</span>
<span><i class="dot" style="background:#f6c85f"></i>posição mais recente</span>
<span><i class="dot" style="background:#65a9ff"></i>trajetória</span>
<span class="muted">A e B não são desenhados nem expostos aos agentes por este observatório.</span>
</div>
<section class="panel">
 <h2>Histórico integral das vidas</h2>
 <p class="muted">Registro do pesquisador: observações, ações, eventos, traces neurais e resultado final. Os filtros abaixo não alteram os dados.</p>
 <div class="controls">
  <label>Indivíduo <select id="lifeIndividual"><option value="">Todos</option></select></label>
  <label>Geração <select id="lifeGeneration"><option value="">Todas</option></select></label>
  <label>Episódio <select id="lifeEpisode"><option value="">Todos</option></select></label>
  <span class="muted" id="lifeCount"></span>
 </div>
 <div class="life-list" id="lifeList"></div>
</section>
<script>
const DATA = __DATA__;
const canvas=document.getElementById('map'),ctx=canvas.getContext('2d');
const individual=document.getElementById('individual');
document.getElementById('mapid').textContent='Mapa: '+DATA.map_id;
for(const id of DATA.individuals){const o=document.createElement('option');o.value=id;o.textContent=id;individual.appendChild(o);}
document.getElementById('total').textContent=DATA.cells.length.toLocaleString('pt-BR');
document.getElementById('visits').textContent=DATA.cells.reduce((n,c)=>n+c.visits,0).toLocaleString('pt-BR');
document.getElementById('members').textContent=DATA.individuals.length;
document.getElementById('generations').textContent=new Set(DATA.cells.flatMap(c=>c.generations)).size;
function draw(){
 const rect=canvas.getBoundingClientRect(),dpr=window.devicePixelRatio||1;
 canvas.width=Math.max(1,Math.floor(rect.width*dpr));canvas.height=Math.max(1,Math.floor(rect.height*dpr));
 ctx.setTransform(dpr,0,0,dpr,0,0);
 const w=rect.width,h=rect.height,scale=Math.min((w-28)/DATA.width,(h-28)/DATA.height);
 const ox=(w-DATA.width*scale)/2,oy=(h-DATA.height*scale)/2;
 ctx.fillStyle='#0b1119';ctx.fillRect(0,0,w,h);
 if(document.getElementById('showGrid').checked&&scale>=3){
  ctx.strokeStyle='rgba(130,155,185,.12)';ctx.lineWidth=1;
  for(let x=0;x<=DATA.width;x+=10){ctx.beginPath();ctx.moveTo(ox+x*scale,oy);ctx.lineTo(ox+x*scale,oy+DATA.height*scale);ctx.stroke();}
  for(let y=0;y<=DATA.height;y+=10){ctx.beginPath();ctx.moveTo(ox,oy+y*scale);ctx.lineTo(ox+DATA.width*scale,oy+y*scale);ctx.stroke();}
 }
 const selected=individual.value;
 const visible=new Set(DATA.cells.filter(c=>!selected||c.individuals.includes(selected)).map(c=>c.x+','+c.y));
 for(const c of DATA.cells){if(!visible.has(c.x+','+c.y))continue;
  ctx.fillStyle='#58d68d';const size=Math.max(1,scale*.88);
  ctx.fillRect(ox+c.x*scale,oy+(DATA.height-1-c.y)*scale,size,size);
 }
 if(document.getElementById('showPaths').checked){
  ctx.lineWidth=Math.max(1,Math.min(2,scale*.55));ctx.strokeStyle='rgba(101,169,255,.62)';
  for(const p of DATA.paths){if(selected&&p.individual_id!==selected)continue;
   if(p.points.length<2)continue;ctx.beginPath();
   p.points.forEach((pt,i)=>{const x=ox+(pt[0]+.5)*scale,y=oy+(DATA.height-1-pt[1]+.5)*scale;i?ctx.lineTo(x,y):ctx.moveTo(x,y);});
   ctx.stroke();
  }
 }
 if(document.getElementById('showPositions').checked){
  for(const p of DATA.positions){if(selected&&p.individual_id!==selected)continue;
   const x=ox+(p.x+.5)*scale,y=oy+(DATA.height-1-p.y+.5)*scale;
   ctx.fillStyle='#f6c85f';ctx.beginPath();ctx.arc(x,y,Math.max(2.5,scale*1.8),0,Math.PI*2);ctx.fill();
  }
 }
}
for(const id of ['individual','showPaths','showPositions','showGrid'])document.getElementById(id).addEventListener('change',draw);
new ResizeObserver(draw).observe(canvas);draw();

const lifeIndividual=document.getElementById('lifeIndividual');
const lifeGeneration=document.getElementById('lifeGeneration');
const lifeEpisode=document.getElementById('lifeEpisode');
const lifeList=document.getElementById('lifeList');
const unique=(values)=>[...new Set(values)].sort((a,b)=>String(a).localeCompare(String(b),'pt-BR',{numeric:true}));
function fillFilter(select,values,allLabel){
 for(const value of unique(values)){const option=document.createElement('option');option.value=String(value);option.textContent=String(value);select.appendChild(option);}
}
fillFilter(lifeIndividual,DATA.lives.map(x=>x.individual_id));
fillFilter(lifeGeneration,DATA.lives.map(x=>x.generation));
fillFilter(lifeEpisode,DATA.lives.map(x=>x.episode_id));
function safe(value){if(value===null||value===undefined)return '';if(typeof value==='string')return value;try{return JSON.stringify(value,null,2);}catch{return String(value);}}
function renderLives(){
 const selected=DATA.lives.filter(l=>
  (!lifeIndividual.value||l.individual_id===lifeIndividual.value)&&
  (!lifeGeneration.value||String(l.generation)===lifeGeneration.value)&&
  (!lifeEpisode.value||l.episode_id===lifeEpisode.value));
 lifeCount.textContent=selected.length+' de '+DATA.lives.length+' vidas';
 lifeList.replaceChildren();
 for(const life of selected){
  const details=document.createElement('details');details.className='life';
  const summary=document.createElement('summary');
  summary.textContent='Geração '+life.generation+' · '+life.individual_id+' · '+life.outcome+' · '+life.score+' pontos';
  details.appendChild(summary);
  const meta=document.createElement('div');meta.className='life-meta';
  meta.textContent='Episódio '+life.episode_id+' · Fase '+life.phase_id+' r'+life.phase_revision+' · '+life.final_tick+' ticks · '+life.events.length+' eventos · '+life.observations.length+' observações · '+life.actions.length+' ações · '+life.network_traces.length+' traces neurais';
  details.appendChild(meta);
  const final=document.createElement('div');final.className='life-meta';
  final.textContent='Resultado: '+life.outcome+' | Score: '+life.score+' | Métricas: '+safe(life.metrics);
  details.appendChild(final);
  const timeline=document.createElement('div');timeline.className='timeline';
  const entries=[
   ...life.observations.map(x=>({tick:x.tick,type:'Observação',data:x.values})),
   ...life.actions.map(x=>({tick:x.tick,type:'Ação',data:x.values})),
   ...life.events.map(x=>({tick:x.tick,type:'Evento · '+x.name,data:x.payload,sequence:x.sequence})),
   ...life.network_traces.map(x=>({tick:x.tick,type:'Trace neural',data:x.trace}))
  ].sort((a,b)=>(a.tick??0)-(b.tick??0)||(a.sequence??0)-(b.sequence??0));
  for(const entry of entries){
   const row=document.createElement('div');row.className='entry';
   const tick=document.createElement('span');tick.textContent='Tick '+(entry.tick??'·');
   const type=document.createElement('span');type.textContent=entry.type;
   const data=document.createElement('pre');data.textContent=safe(entry.data);
   row.append(tick,type,data);timeline.appendChild(row);
  }
  details.appendChild(timeline);
  const states=document.createElement('details');
  const stateSummary=document.createElement('summary');stateSummary.textContent='Estados inicial e final';
  states.appendChild(stateSummary);
  const stateBody=document.createElement('pre');stateBody.textContent=safe(life.individual_state);
  states.appendChild(stateBody);details.appendChild(states);
  lifeList.appendChild(details);
 }
 if(!selected.length){const empty=document.createElement('p');empty.className='muted';empty.textContent='Nenhuma vida corresponde aos filtros.';lifeList.appendChild(empty);}
}
for(const select of [lifeIndividual,lifeGeneration,lifeEpisode])select.addEventListener('change',renderLives);
renderLives();
</script></body></html>""".replace("__DATA__", payload)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Gera um mapa HTML somente leitura das células globais descobertas."
    )
    parser.add_argument("--database", type=Path, required=True,
                        help="SQLite heritage.sqlite3 do experimento 2+X.")
    parser.add_argument("--map-id", default=None,
                        help="ID do mapa; se omitido, exige que exista apenas um.")
    parser.add_argument("--output", type=Path, default=Path("artifacts/spatial-map.html"))
    parser.add_argument("--width", type=int, default=400)
    parser.add_argument("--height", type=int, default=400)
    parser.add_argument(
        "--episodes-database", type=Path, default=None,
        help="SQLite da memória episódica individual; adiciona a linha do tempo completa das vidas.",
    )
    args = parser.parse_args()
    if args.width < 1 or args.height < 1:
        parser.error("--width e --height devem ser positivos.")
    if not args.database.is_file():
        parser.error(f"Banco não encontrado: {args.database}")
    map_id, cells, paths_and_positions = load_map(args.database, args.map_id)
    lives = []
    if args.episodes_database is not None:
        if not args.episodes_database.is_file():
            parser.error(f"Banco episódico não encontrado: {args.episodes_database}")
        lives = load_life_history(args.episodes_database)
    html = render_html(
        map_id, cells, paths_and_positions, args.width, args.height, lives=lives
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(html, encoding="utf-8")
    print(f"Mapa: {map_id}")
    print(f"Células globais marcadas: {len(cells)}")
    print(f"Indivíduos com registros: {len({p['individual_id'] for p in paths_and_positions[-1]['_positions']})}")
    print(f"Vidas completas carregadas: {len(lives)}")
    print(f"Observatório salvo em: {args.output.resolve()}")
    print("Os bancos SQLite foram abertos em modo somente leitura.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

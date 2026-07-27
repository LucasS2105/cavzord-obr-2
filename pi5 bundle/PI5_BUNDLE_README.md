# pi5_bundle.py — Síntese em arquivo único da camada deliberativa Pi5

## O que é

Um único arquivo Python (12.127 linhas) consolidando **tudo** que roda no
Raspberry Pi 5 — Fases 0–2 (compartilhadas com o Pi Zero) + Fases 4–8:

| Fase | Conteúdo original | Nº de arquivos-fonte |
|---|---|---|
| 0 | `software/shared/` | 32 |
| 1 | `communication/` | 13 |
| 2 | `software/{logging,telemetry,diagnostics,watchdog}/` | 18 |
| 3* | `Pi5Bridge` (reutilizado — classe simétrica apesar do nome/pasta) | 1 |
| 4 | `software/{vision,line_following}/` — percepção | 13 |
| 5 | `software/state_machine/` — HFSM (Harel statecharts) | 8 |
| 6 | `software/navigation/` — odometria, A*, Pure Pursuit, VFH-lite | 6 |
| 7 | `software/rescue/` — captura, armazenamento, depósito | 5 |
| 8 | `software/decision_engine/` — fachada de topo | 5 |
| — | `firmware/raspberry_pi5/main.py` — entry point | 1 |
| | **Total** | **102 arquivos → 1 arquivo** |

## Nota sobre o Pi5Bridge reaproveitado

`firmware/raspberry_pi_zero/communication/pi5_bridge.py` foi incluído
neste bundle apesar do nome/pasta sugerirem exclusividade do Pi Zero —
a classe é transporte-agnóstica e simétrica (o parâmetro que importa é o
`ITransport` injetado, não o nó em que roda). Já documentado assim desde
a construção do `firmware/raspberry_pi5/main.py`.

## Metodologia (idêntica à validada no `pi_zero_bundle.py`)

1. **Checagem de colisão de nomes** entre os 102 arquivos-fonte (classes,
   funções e constantes de nível superior) — zero colisões encontradas
   (diferente do bundle do Pi Zero, que teve uma colisão de constante
   resolvida; aqui não há nenhuma).
2. `scripts/build_bundle_pi5.py` monta o arquivo na ordem de dependência,
   removendo imports internos (absolutos `software.`/`communication.`/
   `firmware.` e relativos `from .`/`from ..`) em qualquer nível de
   indentação — incluindo os imports **dinâmicos dentro de corpos de
   função**, que este projeto usa extensivamente para evitar dependência
   circular (ex.: `RescueCoordinator._start_navigation_to_victim()` importa
   `AStarPlanner` só quando chamado).
3. Remove blocos `if TYPE_CHECKING:` inteiros (inertes em runtime).
4. Preserva imports externos (stdlib, `pyyaml`) no lugar original de
   cada seção.

## Validação executada (três camadas + integração profunda)

1. **Compilação**: `python3 -m py_compile pi5_bundle.py` — OK de primeira.
2. **Carregamento**: módulo importa sem exceção; todas as **36 classes-chave**
   de todas as fases (0 a 8) presentes e acessíveis.
3. **Execução real**: `main()` roda em modo `--mock` com a configuração
   real do projeto, completando 5 ciclos do `DecisionEngine.tick()` e
   retornando `0` — idêntico ao `firmware/raspberry_pi5/main.py` modular.
4. **Integração profunda entre fases**, especificamente direcionada aos
   pontos mais arriscados de uma fusão de 102 arquivos:
   - HSM completa `BOOT → INITIALIZATION → SELF_TEST → CALIBRATION →
     WAIT_START_BUTTON → FOLLOW_LINE` (exercita `robot_hsm.py` + os 4
     arquivos de estados simultaneamente);
   - `SensorFusionController` — cascata Kalman1D → ComplementaryFilter
     (Fase 4 `line_following` + `vision.filters`);
   - `RescueStrategy.decide_next_action()` — árvore de decisão completa
     (Fase 7, `victim_manager` + `compartment_manager`);
   - `AStarPlanner.plan()` → `TrajectoryFollower.compute()` encadeados
     (Fase 6, `mapping` + `path_planning` + `trajectory`).

Todos os 4 testes de integração profunda passaram, além da varredura
final confirmando **zero imports internos remanescentes** no arquivo.

## Como usar no Pi5 real

```bash
scp pi5_bundle.py pi@pi5.local:/home/pi/obr-robot/
scp -r config/ pi@pi5.local:/home/pi/obr-robot/

# No Pi5:
cd /home/pi/obr-robot
pip install pyyaml pyserial --break-system-packages   # sem RPi.GPIO/smbus2/spidev — Pi5 nao toca hardware
python3 pi5_bundle.py --config config/
```

Mesmos argumentos do `main.py` modular original:
- `--config PATH` — diretório de configuração (default: `./config`)
- `--mock` — usa `LoopbackTransport` (bancada sem Pi Zero real emparelhado)

## Par completo de bundles

Este arquivo é o par natural de `pi_zero_bundle.py` (já entregue). Juntos,
os dois arquivos somam **169 arquivos-fonte fundidos em 2 arquivos**,
um para cada Raspberry Pi — o deploy de campo completo do robô se resume a:

```bash
scp pi_zero_bundle.py pi@pizero.local:/home/pi/obr-robot/
scp pi5_bundle.py      pi@pi5.local:/home/pi/obr-robot/
scp -r config/          pi@pizero.local:/home/pi/obr-robot/
scp -r config/          pi@pi5.local:/home/pi/obr-robot/
```

## Quando usar o bundle vs. a árvore modular

Mesma diretriz do `pi_zero_bundle.py`: desenvolvimento e testes (219
testes de integração das fases) sempre na árvore modular; o bundle é
exclusivamente para deploy de campo e auditoria de leitura única.

**Nunca editar o bundle diretamente.** Regenerar com:
```bash
python3 scripts/build_bundle_pi5.py
```

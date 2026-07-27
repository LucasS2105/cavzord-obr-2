# pi_zero_bundle.py — Síntese em arquivo único do firmware Pi Zero

## O que é

Um único arquivo Python (7921 linhas) consolidando **tudo** que roda no
Raspberry Pi Zero 2W — Fases 0 a 3 do projeto:

| Fase | Conteúdo original | Nº de arquivos-fonte |
|---|---|---|
| 0 | `software/shared/` (contratos, tipos, exceções) | 32 |
| 1 | `communication/` (protocolo UART, barramento, heartbeat) | 13 |
| 2 | `software/{logging,telemetry,diagnostics,watchdog}/` | 18 |
| 3 | `firmware/raspberry_pi_zero/` (drivers, PID, atuadores, `main.py`) | 21 |
| | **Total** | **67 arquivos → 1 arquivo** |

## Como foi gerado

Não é uma colagem manual. `scripts/build_bundle.py` monta o arquivo
programaticamente:

1. Lê os 67 arquivos-fonte **na ordem de dependência** (utils → enums →
   exceptions → models → interfaces → protocols → events → messages →
   comunicação → observabilidade → firmware);
2. Remove imports internos (`from software...`, `from communication...`,
   `from firmware...`, incluindo variantes relativas `from .` / `from ..`),
   tanto no nível de módulo quanto dentro de corpos de função;
3. Remove blocos `if TYPE_CHECKING:` inteiros (inertes em runtime, existiam
   só para type hints);
4. Resolve a única colisão de nome real encontrada (`_DT_MIN_S`/`_DT_MAX_S`
   definidos both em `pid_controller.py` e `control_loop.py` — valores
   idênticos, mantida uma só definição);
5. Preserva os imports externos (stdlib, `pyserial`, `smbus2`, `spidev`,
   `yaml`) **no lugar original** de cada seção — inclusive dentro de blocos
   `try/except ImportError` das bibliotecas de hardware opcionais.

## Validação executada (não apenas sintaxe)

Antes de qualquer coisa, confirmei que **não há nenhuma colisão de nome**
entre os 67 arquivos (classes, funções e constantes de nível superior) —
só então a fusão em um único namespace é segura.

Depois, três camadas de verificação real:

1. **Compilação**: `python3 -m py_compile pi_zero_bundle.py` — OK.
2. **Carregamento**: o módulo importa sem exceção e todas as 19 classes-chave
   de todas as fases estão presentes (`RobotException`, `Message`,
   `PIDController`, `ControlLoop`, `Watchdog`, `Pi5Bridge` etc.).
3. **Execução real**: `main()` do bundle roda em modo `--mock` com a
   configuração real do projeto (`config/*.yaml`), até completar o
   `SelfTest` embutido com sucesso (`SystemExit(0)`) — mesmo resultado do
   `main.py` modular original.

Verificações adicionais direcionadas aos pontos mais arriscados da fusão:
- `CommunicationLoopbackHealthCheck.run()` (tem imports internos **dinâmicos**
  dentro do próprio método) — executou e retornou `passed=True`;
- Pipeline `encode_frame` → `FrameDecoder` — roundtrip correto;
- `PIDController.compute()` — matemática íntegra após a resolução da
  colisão de constantes.

## Como usar no Pi Zero real

```bash
# Copiar apenas 2 itens para o Pi Zero: o bundle e a pasta config/
scp pi_zero_bundle.py pi@pizero.local:/home/pi/obr-robot/
scp -r config/ pi@pizero.local:/home/pi/obr-robot/

# No Pi Zero:
cd /home/pi/obr-robot
pip install pyserial RPi.GPIO smbus2 spidev pyyaml --break-system-packages
python3 pi_zero_bundle.py --config config/
```

Aceita os mesmos argumentos do `main.py` modular original:
- `--config PATH` — diretório de configuração (default: `./config`)
- `--mock` — usa `MockGPIO`/`LoopbackTransport` para bancada sem hardware

## Quando usar o bundle vs. a árvore modular

| Cenário | Recomendado |
|---|---|
| Desenvolvimento, manutenção, adicionar features | **Árvore modular** (`software/`, `communication/`, `firmware/`) |
| Rodar os 219 testes de integração das fases | **Árvore modular** (o bundle não tem suíte de testes própria) |
| Deploy rápido em campo, 1 arquivo para copiar | **Bundle** |
| Inspeção/auditoria de tudo que roda no Pi Zero em um só lugar | **Bundle** |

**O bundle NUNCA deve ser editado diretamente.** Qualquer mudança de
comportamento deve ser feita nos arquivos-fonte modulares e o bundle
regenerado com `python3 scripts/build_bundle.py`.

## Regenerar o bundle após mudanças no código-fonte

```bash
python3 scripts/build_bundle.py
# Gera pi_zero_bundle.py na raiz do projeto
```

Se uma nova colisão de nome for introduzida por uma mudança futura no
código-fonte, rode a verificação de colisão antes de regenerar:

```bash
grep -rhn "^class \|^def " software/shared communication software/logging \
  software/telemetry software/diagnostics software/watchdog \
  firmware/raspberry_pi_zero --include="*.py" \
  | sed -E 's/^[^:]+:[0-9]+:(class|def) //; s/[(:].*//' \
  | sort | uniq -c | sort -rn | awk '$1 > 1 {print}'
```

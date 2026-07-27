"""
pi_zero_bundle.py — SÍNTESE em arquivo único de tudo que roda no Raspberry Pi Zero 2W.

===============================================================================
ARQUIVO GERADO — não editar diretamente
===============================================================================
Este arquivo consolida, em ordem de dependência, os módulos das Fases 0-3
do projeto OBR Rescue Robot 2026:

  Fase 0 — software/shared/           (contratos, tipos, exceções)
  Fase 1 — communication/              (protocolo UART, barramento, heartbeat)
  Fase 2 — software/logging|telemetry|diagnostics|watchdog/
  Fase 3 — firmware/raspberry_pi_zero/ (drivers, PID, atuadores, ControlLoop, main)

Gerado por scripts/build_bundle.py a partir dos arquivos-fonte modulares,
que permanecem a ÚNICA fonte de verdade para desenvolvimento e manutenção.
Este bundle existe para simplificar o deploy de campo (um único arquivo
para copiar ao Pi Zero, sem necessidade de montar a árvore de pacotes
Python completa) — ver FASE_BUNDLE_README.md para instruções de uso.

Cada seção abaixo preserva o import externo original do arquivo-fonte
(stdlib ou biblioteca de terceiros como pyserial/smbus2/spidev/yaml) em
seu próprio local — Python tolera reimportação do mesmo módulo sem
custo relevante (cache em sys.modules), o que evita a complexidade e
os riscos de "hoisting" de imports para um bloco único no topo
(especialmente para os imports opcionais de hardware, que vivem dentro
de blocos try/except ImportError e precisam manter sua indentação).

Toda a fundamentação teórica (CRC-8, PID com anti-windup, Pure Pursuit,
Vector Field Histogram, etc.) documentada nos arquivos originais foi
preservada nos docstrings abaixo.
===============================================================================
"""
from __future__ import annotations



# ============================================================================
# ORIGEM: software/shared/utils/time_utils.py
# ============================================================================
"""
Funções de tempo.

Usa-se time.monotonic() (e não time.time()) para qualquer medição de
intervalo/timeout, pois o relógio monotônico não sofre saltos por
ajuste de NTP/RTC - requisito básico para watchdogs e laços de
controle confiáveis.
"""
import time


def monotonic_timestamp_ms() -> int:
    """Timestamp monotônico em milissegundos - usar para deltas de tempo."""
    return int(time.monotonic() * 1000)


def wall_clock_timestamp_ms() -> int:
    """Timestamp de relógio de parede em milissegundos - usar apenas para logs/telemetria."""
    return int(time.time() * 1000)



# ============================================================================
# ORIGEM: software/shared/utils/id_generator.py
# ============================================================================
"""Geração de identificadores únicos para mensagens, eventos e vítimas."""
import uuid


def generate_id(prefix: str = "") -> str:
    """
    Gera um identificador curto e único.

    Trunca o UUID4 para 12 caracteres hexadecimais: suficiente para
    evitar colisões práticas no escopo de uma única execução de
    missão, mantendo as mensagens de log/telemetria legíveis.
    """
    suffix = uuid.uuid4().hex[:12]
    return f"{prefix}-{suffix}" if prefix else suffix



# ============================================================================
# ORIGEM: software/shared/utils/math_utils.py
# ============================================================================
"""Funções matemáticas auxiliares, puras e sem estado."""
import math


def clamp(value: float, min_value: float, max_value: float) -> float:
    """Restringe ``value`` ao intervalo [min_value, max_value]."""
    return max(min_value, min(value, max_value))


def lerp(a: float, b: float, t: float) -> float:
    """Interpolação linear entre ``a`` e ``b``, com t tipicamente em [0, 1]."""
    return a + (b - a) * t


def normalize_angle_rad(angle_rad: float) -> float:
    """Normaliza um ângulo para o intervalo (-pi, pi] - útil em odometria/pose."""
    angle = math.fmod(angle_rad + math.pi, 2 * math.pi)
    if angle < 0:
        angle += 2 * math.pi
    return angle - math.pi



# ============================================================================
# ORIGEM: software/shared/constants/physical.py
# ============================================================================
"""
Constantes físicas e dimensionais do robô.

ATENÇÃO: os valores abaixo são placeholders de referência (ordem de
grandeza típica para robôs de Resgate Nível 2). Como o hardware já
foi finalizado, estes valores DEVEM ser substituídos pelos valores
reais medidos/calibrados na bancada antes da Fase 3 (firmware
reativo), via config/robot.yaml - este módulo expõe apenas os nomes
e tipos que o restante do software deve referenciar, evitando
"números mágicos" espalhados pelo código (boa prática de
manutenibilidade).
"""

# --- Geometria do chassi -----------------------------------------------
WHEEL_DIAMETER_MM: float = 60.0          # diâmetro efetivo da esteira/roda motriz
TRACK_GAUGE_MM: float = 150.0            # distância entre os centros das esteiras (eixo de giro diferencial)
ROBOT_LENGTH_MM: float = 220.0
ROBOT_WIDTH_MM: float = 180.0
ROBOT_HEIGHT_MM: float = 160.0

# --- Limites cinemáticos -------------------------------------------------
MAX_LINEAR_SPEED_MM_S: float = 450.0
MAX_ANGULAR_SPEED_RAD_S: float = 4.5

# --- Garra de resgate -----------------------------------------------------
GRABBER_MAX_PAYLOAD_G: float = 50.0
GRABBER_ELEVATION_RANGE_DEG: tuple[float, float] = (0.0, 120.0)
GRABBER_CLAW_RANGE_DEG: tuple[float, float] = (0.0, 90.0)

# --- Arena (conforme regulamento OBR - Resgate Nível 2) -------------------
LINE_WIDTH_MM: float = 19.0              # largura padrão da linha-guia
ARENA_TILE_SIZE_MM: float = 300.0



# ============================================================================
# ORIGEM: software/shared/constants/timing.py
# ============================================================================
"""
Constantes temporais do sistema.

Fundamentação: em uma arquitetura distribuída com um laço de
controle determinístico (Pi Zero) e um laço deliberativo mais lento
(Pi5), a literatura de sistemas de tempo real recomenda definir
explicitamente as frequências de cada camada e a margem de
tolerância de cada watchdog - caso contrário, jitter de comunicação
é facilmente confundido com falha de hardware durante a depuração.
"""

# --- Frequência dos laços de controle -------------------------------------
CONTROL_LOOP_FREQUENCY_HZ: float = 100.0          # laço PID no Pi Zero (camada reativa)
CONTROL_LOOP_PERIOD_MS: float = 1000.0 / CONTROL_LOOP_FREQUENCY_HZ
DECISION_LOOP_FREQUENCY_HZ: float = 20.0          # laço do Decision Engine no Pi5 (camada deliberativa)
VISION_LOOP_FREQUENCY_HZ: float = 15.0            # taxa de leitura/inferência da HuskyLens

# --- Watchdog e segurança --------------------------------------------------
WATCHDOG_TIMEOUT_MS: int = 500       # tempo máximo sem heartbeat antes do fail-safe
EMERGENCY_STOP_REACTION_MS: int = 50 # tempo máximo entre detecção de falha e parada dos motores

# --- Comunicação ------------------------------------------------------------
HEARTBEAT_INTERVAL_MS: int = 100
COMMUNICATION_TIMEOUT_MS: int = 300
COMMUNICATION_MAX_RETRIES: int = 3

# --- Inicialização (fluxo BOOT -> WAIT START BUTTON) -----------------------
SELF_TEST_TIMEOUT_MS: int = 5000
CALIBRATION_TIMEOUT_MS: int = 10000



# ============================================================================
# ORIGEM: software/shared/constants/communication.py
# ============================================================================
"""
Constantes do protocolo de comunicação Pi5 <-> Pi Zero (UART).

Estes valores definem apenas o "vocabulário" do protocolo; a
implementação do framing, checksum e serialização pertence à Fase 1
(communication/protocol, communication/serializer). Mantê-los aqui
evita duplicação entre o serializer e qualquer módulo que precise
referenciá-los (ex.: diagnostics, testes de integração).
"""

UART_BAUD_RATE: int = 115200
UART_PORT_PI5: str = "/dev/ttyAMA0"
UART_PORT_PI_ZERO: str = "/dev/serial0"

FRAME_START_BYTE: int = 0x7E
FRAME_END_BYTE: int = 0x7F
FRAME_ESCAPE_BYTE: int = 0x7D

PROTOCOL_VERSION: int = 1

# Revisado na Fase 1 a partir de medicao real: o envelope JSON de um
# Message simples (sem payload) ja ocupa ~170 bytes (message_id,
# timestamp_ms, origin, destination, priority, command); com um
# payload tipico de poucos campos numericos, chega a ~220-260 bytes.
# O valor original de 64 bytes (placeholder da Fase 0) era
# insuficiente e so foi detectado pelo teste de integracao end-to-end
# do serializer - exatamente o tipo de defeito que a integracao
# bottom-up deve expor o quanto antes. 512 bytes deixa margem
# confortavel sem comprometer a taxa de quadros a 100 Hz em 115200 bps.
MAX_PAYLOAD_SIZE_BYTES: int = 512



# ============================================================================
# ORIGEM: software/shared/enums/robot_state.py
# ============================================================================
"""
Estados principais da máquina de estados hierárquica (HFSM) global.

Corresponde 1:1 ao fluxo descrito no documento "Máquina de Estados":
BOOT -> INITIALIZATION -> SELF_TEST -> CALIBRATION -> WAIT_START_BUTTON
-> FOLLOW_LINE -> ENTER_RESCUE -> FOLLOW_EXIT -> FINISH -> STOP.

EMERGENCY_STOP é um estado adicional, não listado no fluxograma
original, mas necessário pela exigência regulamentar de autonomia
total (sem intervenção humana): qualquer falha não recuperável deve
levar a um estado seguro e determinístico, nunca a um comportamento
indefinido.
"""
from enum import Enum, auto


class RobotState(Enum):
    BOOT = auto()
    INITIALIZATION = auto()
    SELF_TEST = auto()
    CALIBRATION = auto()
    WAIT_START_BUTTON = auto()
    FOLLOW_LINE = auto()
    ENTER_RESCUE = auto()
    FOLLOW_EXIT = auto()
    FINISH = auto()
    STOP = auto()
    EMERGENCY_STOP = auto()



# ============================================================================
# ORIGEM: software/shared/enums/sub_states.py
# ============================================================================
"""
Substados aninhados dos estados compostos FOLLOW_LINE e ENTER_RESCUE.

Modelar estes substados como enumerações próprias (em vez de
strings livres) é o que permite implementar a máquina de estados da
Fase 5 como um statechart hierárquico (Harel, 1987) com verificação
estática de transições válidas, em vez de um conjunto de strings
sujeito a erros de digitação.
"""
from enum import Enum, auto


class FollowLineSubState(Enum):
    NOMINAL = auto()        # seguimento de linha em regime permanente
    CURVE = auto()
    GAP = auto()
    RAMP = auto()
    BUMP = auto()
    INTERSECTION = auto()
    DEAD_END = auto()
    OBSTACLE = auto()
    SILVER_LINE = auto()    # entrada da sala de resgate
    RED_LINE = auto()       # fim de percurso


class RescueSubState(Enum):
    MAP_ROOM = auto()
    FIND_VICTIMS = auto()
    PICK_VICTIM = auto()
    STORE_VICTIM = auto()
    FIND_NEXT = auto()
    DEPOSIT = auto()
    EXIT_ROOM = auto()



# ============================================================================
# ORIGEM: software/shared/enums/victim.py
# ============================================================================
"""Classificação e ciclo de vida das vítimas resgatadas."""
from enum import Enum, auto


class VictimType(Enum):
    LIVE = "prateada"   # compartimento de vítimas vivas
    DEAD = "preta"       # compartimento de vítimas mortas


class VictimStatus(Enum):
    DETECTED = auto()
    CONFIRMED = auto()
    CAPTURED = auto()
    STORED = auto()
    DEPOSITED = auto()



# ============================================================================
# ORIGEM: software/shared/enums/message_types.py
# ============================================================================
"""
Vocabulário do barramento de mensagens (Message Bus / Event Bus).

MessagePriority segue a convenção comum em sistemas de tempo real
(quanto menor o valor inteiro, maior a prioridade), compatível com
filas de prioridade (heapq) que o message_bus da Fase 1 poderá usar
internamente.
"""
from enum import Enum, IntEnum, auto


class MessagePriority(IntEnum):
    CRITICAL = 0   # ex.: parada de emergência, watchdog
    HIGH = 1       # ex.: comandos de atuação em tempo real
    NORMAL = 2     # ex.: telemetria, eventos de percepção
    LOW = 3        # ex.: logs, diagnósticos não urgentes


class MessageOrigin(Enum):
    PI5 = "raspberry_pi_5"
    PI_ZERO = "raspberry_pi_zero_2w"


class CommandType(Enum):
    MOVE = auto()
    SET_MOTOR_SPEED = auto()
    SET_SERVO_ANGLE = auto()
    GRABBER_OPEN = auto()
    GRABBER_CLOSE = auto()
    GRABBER_ELEVATE = auto()
    GRABBER_LOWER = auto()
    SET_PID_GAINS = auto()
    STOP_ALL = auto()
    REQUEST_STATUS = auto()
    HEARTBEAT = auto()
    SENSOR_TELEMETRY = auto()   # Pi Zero -> Pi5: posição de linha, distância, marcação de cor, odometria



# ============================================================================
# ORIGEM: software/shared/enums/sensor_types.py
# ============================================================================
"""Identificadores de sensores e categorias de leitura semântica."""
from enum import Enum, auto


class SensorID(Enum):
    HUSKYLENS = "huskylens"
    QTR8A = "qtr8a"
    VL53L0X = "vl53l0x"
    TCS34725 = "tcs34725"


class ObstacleType(Enum):
    NONE = auto()
    WALL = auto()
    BLOCK = auto()
    RAMP_EDGE = auto()
    UNKNOWN = auto()


class LineColorMarker(Enum):
    NONE = auto()
    BLACK = auto()    # faixa preta - saída do percurso/encerramento
    SILVER = auto()   # faixa prateada - entrada da sala de resgate
    RED = auto()       # faixa vermelha - término do percurso
    GREEN = auto()     # marcação verde



# ============================================================================
# ORIGEM: software/shared/enums/actuator_types.py
# ============================================================================
"""Identificadores de canais de atuadores e estados da garra."""
from enum import Enum, auto


class MotorChannel(Enum):
    LEFT = "left_track"
    RIGHT = "right_track"


class ServoChannel(Enum):
    GRABBER_ELEVATION = "elevation"
    GRABBER_HORIZONTAL = "horizontal"
    GRABBER_CLAW_LEFT = "claw_left"
    GRABBER_CLAW_RIGHT = "claw_right"


class GrabberState(Enum):
    IDLE = auto()
    OPENING = auto()
    CLOSING = auto()
    ELEVATING = auto()
    LOWERING = auto()
    TRANSPORTING = auto()
    RELEASING = auto()



# ============================================================================
# ORIGEM: software/shared/exceptions/base.py
# ============================================================================
"""Exceção raiz do sistema."""
from typing import Any


class RobotException(Exception):
    """
    Exceção base de todo o projeto.

    Carrega um dicionário de contexto opcional para que o logging
    (Fase 2) possa registrar a falha de forma estruturada, sem
    necessidade de parsear a mensagem de texto.
    """

    def __init__(self, message: str, context: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.context = context or {}

    def __str__(self) -> str:
        if self.context:
            return f"{self.message} | contexto={self.context}"
        return self.message



# ============================================================================
# ORIGEM: software/shared/exceptions/communication_exceptions.py
# ============================================================================
"""Exceções relativas ao barramento UART Pi5 <-> Pi Zero."""


class CommunicationException(RobotException):
    """Falha genérica de comunicação entre os dois SBCs."""


class FrameCorruptedException(CommunicationException):
    """Quadro recebido falhou na verificação de checksum/framing."""


class CommunicationTimeoutException(CommunicationException):
    """Nenhuma resposta recebida dentro de COMMUNICATION_TIMEOUT_MS."""


class HeartbeatLostException(CommunicationException):
    """Heartbeat não recebido dentro do prazo - ver WATCHDOG_TIMEOUT_MS."""



# ============================================================================
# ORIGEM: software/shared/exceptions/sensor_exceptions.py
# ============================================================================
"""Exceções relativas à leitura e calibração de sensores."""


class SensorException(RobotException):
    """Falha genérica de sensor."""


class SensorTimeoutException(SensorException):
    """Sensor não respondeu dentro do prazo esperado."""


class SensorCalibrationException(SensorException):
    """Falha durante a rotina de calibração (ver Fase de Calibração)."""


class SensorReadingInvalidException(SensorException):
    """Leitura fora da faixa fisicamente plausível (provável ruído/falha)."""



# ============================================================================
# ORIGEM: software/shared/exceptions/actuator_exceptions.py
# ============================================================================
"""Exceções relativas a motores e servos."""


class ActuatorException(RobotException):
    """Falha genérica de atuador."""


class ActuatorTimeoutException(ActuatorException):
    """Atuador não confirmou execução do comando a tempo."""


class ActuatorOutOfRangeException(ActuatorException):
    """Comando solicitado excede os limites físicos do atuador."""



# ============================================================================
# ORIGEM: software/shared/exceptions/state_machine_exceptions.py
# ============================================================================
"""Exceções relativas à máquina de estados hierárquica."""


class StateMachineException(RobotException):
    """Falha genérica da máquina de estados."""


class InvalidTransitionException(StateMachineException):
    """Transição solicitada não é válida a partir do estado atual."""



# ============================================================================
# ORIGEM: software/shared/exceptions/safety_exceptions.py
# ============================================================================
"""
Exceções de segurança operacional.

Estas exceções devem, em última instância, ser tratadas pelo
watchdog (Fase 2) levando o robô ao estado RobotState.EMERGENCY_STOP
- nunca devem ser silenciosamente ignoradas, dado o requisito
regulamentar de autonomia total sem intervenção humana.
"""


class SafetyException(RobotException):
    """Falha genérica de segurança operacional."""


class WatchdogTimeoutException(SafetyException):
    """O watchdog não recebeu sinal de vida dentro do prazo configurado."""


class EmergencyStopException(SafetyException):
    """Condição que exige parada de emergência imediata dos atuadores."""



# ============================================================================
# ORIGEM: software/shared/models/sensor_models.py
# ============================================================================
"""
Modelos de leitura de sensores.

Cada classe representa a saída JÁ ESTRUTURADA de um driver (ver
software.shared.interfaces.sensor_interface). O dado bruto (bytes do
UART/I2C) nunca deve atravessar a fronteira do driver - apenas estas
estruturas tipadas, o que torna a fusão sensorial (Fase 4) e os
testes unitários independentes do hardware físico.
"""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HuskyLensBlock:
    """Bloco/ID reconhecido pela HuskyLens (linha, vítima ou marcação)."""
    block_id: int
    x_center: int
    y_center: int
    width: int
    height: int
    timestamp_ms: int


@dataclass(frozen=True, slots=True)
class DistanceReading:
    """Leitura do sensor ToF VL53L0X."""
    distance_mm: float
    timestamp_ms: int
    is_valid: bool = True


@dataclass(frozen=True, slots=True)
class ColorReading:
    """Leitura RGB+Clear do sensor TCS34725."""
    red: int
    green: int
    blue: int
    clear: int
    timestamp_ms: int


@dataclass(frozen=True, slots=True)
class LineSensorArray:
    """Leitura do array óptico QTR-8A (8 canais analógicos)."""
    channel_values: tuple[int, ...]   # 8 valores, tipicamente 0-1023 ou normalizados 0-1
    timestamp_ms: int

    def __post_init__(self) -> None:
        if len(self.channel_values) != 8:
            raise ValueError(
                f"QTR-8A deve ter 8 canais, recebido {len(self.channel_values)}"
            )



# ============================================================================
# ORIGEM: software/shared/models/motion_models.py
# ============================================================================
"""Modelos de pose, velocidade e trajetória (usados por navigation/ e PID)."""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Pose2D:
    """Pose no plano: posição (x, y) em mm e orientação theta em radianos."""
    x_mm: float
    y_mm: float
    theta_rad: float


@dataclass(frozen=True, slots=True)
class Velocity:
    """Velocidade de corpo rígido no modelo de acionamento diferencial."""
    linear_mm_s: float
    angular_rad_s: float


@dataclass(frozen=True, slots=True)
class Waypoint:
    """Ponto de passagem usado pelo path_planning (Fase 6)."""
    pose: Pose2D
    label: str = ""



# ============================================================================
# ORIGEM: software/shared/models/victim_models.py
# ============================================================================
"""Modelo de registro de vítima ao longo do seu ciclo de vida."""
from dataclasses import dataclass, field
from typing import Optional



@dataclass(slots=True)
class VictimRecord:
    """
    Registro mutável de uma vítima detectada.

    Diferente dos modelos de leitura sensorial (imutáveis), este
    modelo é mutável de propósito: representa uma entidade com
    identidade e ciclo de vida (detectada -> confirmada -> capturada
    -> armazenada -> depositada), atualizada pelo victim_manager
    (Fase 7) conforme o resgate avança.
    """
    victim_id: str
    victim_type: VictimType
    status: VictimStatus
    detected_at_ms: int
    position: Optional[Pose2D] = None
    history: list[VictimStatus] = field(default_factory=list)

    def advance_status(self, new_status: VictimStatus) -> None:
        """Avança o status da vítima, preservando o histórico de transições."""
        self.history.append(self.status)
        self.status = new_status



# ============================================================================
# ORIGEM: software/shared/models/robot_status_model.py
# ============================================================================
"""Snapshot consolidado do estado do robô, usado por telemetry/diagnostics."""
from dataclasses import dataclass, field
from typing import Optional



@dataclass(slots=True)
class RobotStatusSnapshot:
    """Fotografia do estado do robô em um instante - payload típico de telemetria."""
    state: RobotState
    sub_state_name: Optional[str]
    battery_voltage: float
    uptime_ms: int
    last_heartbeat_ms: int
    active_errors: list[str] = field(default_factory=list)



# ============================================================================
# ORIGEM: software/shared/interfaces/sensor_interface.py
# ============================================================================
"""Interface base para drivers de sensores (firmware/raspberry_pi_zero/drivers)."""
from abc import ABC, abstractmethod
from typing import Any



class ISensorDriver(ABC):
    """
    Contrato que todo driver de sensor concreto deve respeitar.

    A separação entre ``read()`` (operação de alta frequência, deve
    ser rápida e não-bloqueante sempre que possível) e
    ``calibrate()`` (operação de baixa frequência, executada apenas
    na fase CALIBRATION) é deliberada: mistura-las dificultaria
    garantir o tempo de ciclo do laço de controle (Fase 3).
    """

    @property
    @abstractmethod
    def sensor_id(self) -> SensorID:
        """Identificador único do sensor."""

    @abstractmethod
    def read(self) -> Any:
        """Realiza uma leitura e retorna um modelo de software.shared.models."""

    @abstractmethod
    def calibrate(self) -> None:
        """Executa a rotina de calibração do sensor."""

    @abstractmethod
    def is_healthy(self) -> bool:
        """Indica se o sensor está respondendo dentro dos parâmetros esperados."""



# ============================================================================
# ORIGEM: software/shared/interfaces/actuator_interface.py
# ============================================================================
"""Interface base para drivers de atuadores (motores e servos)."""
from abc import ABC, abstractmethod
from typing import Any


class IActuatorDriver(ABC):
    """
    Contrato que todo driver de atuador concreto deve respeitar.

    ``stop()`` é obrigatório e deve ser idempotente e seguro para
    chamada a qualquer momento - é o método invocado pelo watchdog
    (Fase 2) em caso de EmergencyStopException.
    """

    @abstractmethod
    def execute(self, command: Any) -> None:
        """Executa um comando (ex.: MoveCommand, ServoCommand) sobre o atuador."""

    @abstractmethod
    def stop(self) -> None:
        """Leva o atuador a um estado seguro e parado, de forma idempotente."""

    @abstractmethod
    def get_status(self) -> Any:
        """Retorna o estado atual do atuador."""



# ============================================================================
# ORIGEM: software/shared/interfaces/controller_interface.py
# ============================================================================
"""Interface base para controladores de malha fechada (ex.: PID)."""
from abc import ABC, abstractmethod


class IController(ABC):
    """
    Contrato genérico de controlador.

    Modelado de forma agnóstica ao tipo de controlador (PID,
    feed-forward, etc.) para que software/line_following/pid possa
    ser substituído ou estendido (ex.: PID com anti-windup, ou um
    controlador feed-forward + PID) sem alterar quem o consome.
    """

    @abstractmethod
    def compute(self, setpoint: float, measured_value: float, dt_s: float) -> float:
        """Calcula o sinal de controle a partir do erro (setpoint - measured_value)."""

    @abstractmethod
    def reset(self) -> None:
        """Zera o estado interno do controlador (ex.: termo integral acumulado)."""



# ============================================================================
# ORIGEM: software/shared/protocols/messaging_protocol.py
# ============================================================================
"""
Contrato estrutural do barramento de mensagens (Publish-Subscribe).

A implementação concreta (communication/message_bus, Fase 1) pode
usar fila em memória, multiprocessing.Queue ou até um broker externo
- qualquer módulo que dependa apenas de IMessageBus não precisa
saber qual. Este é o padrão Publish-Subscribe clássico, que
desacopla temporal e espacialmente produtores e consumidores de
eventos (ex.: o driver de visão publica VictimDetectedEvent sem
saber quem, no Decision Engine, está inscrito para reagir a ele).
"""
from typing import Any, Callable, Protocol

EventCallback = Callable[[Any], None]


class IPublisher(Protocol):
    def publish(self, topic: str, event: Any) -> None:
        ...


class ISubscriber(Protocol):
    def subscribe(self, topic: str, callback: EventCallback) -> None:
        ...

    def unsubscribe(self, topic: str, callback: EventCallback) -> None:
        ...


class IMessageBus(IPublisher, ISubscriber, Protocol):
    """União dos papéis de publicador e assinante - contrato completo do barramento."""



# ============================================================================
# ORIGEM: software/shared/protocols/logging_protocol.py
# ============================================================================
"""
Contrato estrutural de logging.

Definir este contrato em shared/ (em vez de importar diretamente de
software/logging) evita dependência circular: módulos de baixo
nível (drivers, controllers) podem receber um ILogger por injeção de
dependência sem importar o pacote de logging completo.
"""
from typing import Any, Protocol


class ILogger(Protocol):
    def debug(self, message: str, **context: Any) -> None: ...
    def info(self, message: str, **context: Any) -> None: ...
    def warning(self, message: str, **context: Any) -> None: ...
    def error(self, message: str, **context: Any) -> None: ...
    def critical(self, message: str, **context: Any) -> None: ...



# ============================================================================
# ORIGEM: software/shared/protocols/state_machine_protocol.py
# ============================================================================
"""Contrato estrutural mínimo de uma máquina de estados hierárquica."""
from typing import Any, Protocol



class IStateMachine(Protocol):
    @property
    def current_state(self) -> RobotState: ...

    def handle_event(self, event: Any) -> None:
        """Processa um evento do barramento, podendo disparar uma transição."""
        ...

    def can_transition_to(self, target_state: RobotState) -> bool:
        """Verifica se a transição para ``target_state`` é válida a partir do estado atual."""
        ...



# ============================================================================
# ORIGEM: software/shared/events/base_event.py
# ============================================================================
"""
Classe base de evento.

Todo evento carrega event_id (rastreabilidade ponta-a-ponta entre
logs do Pi5 e do Pi Zero), timestamp_ms (relógio monotônico) e
source (qual módulo o publicou) - os três campos mínimos exigidos
pelo módulo de logging (Fase 2) para reconstrução de causalidade
durante a análise pós-competição.
"""
from dataclasses import dataclass, field



@dataclass(frozen=True, slots=True)
class Event:
    source: str
    event_id: str = field(default_factory=lambda: generate_id("evt"))
    timestamp_ms: int = field(default_factory=monotonic_timestamp_ms)



# ============================================================================
# ORIGEM: software/shared/events/perception_events.py
# ============================================================================
"""Eventos publicados pela camada de percepção (software/vision, line_following)."""
from dataclasses import dataclass



@dataclass(frozen=True, slots=True)
class LineLostEvent(Event):
    """Disparado quando nem HuskyLens nem QTR-8A detectam a linha-guia."""


@dataclass(frozen=True, slots=True)
class ObstacleDetectedEvent(Event):
    distance_mm: float = 0.0
    obstacle_type: ObstacleType = ObstacleType.UNKNOWN


@dataclass(frozen=True, slots=True)
class VictimDetectedEvent(Event):
    victim_type: VictimType = VictimType.LIVE
    position: Pose2D | None = None


@dataclass(frozen=True, slots=True)
class ColorMarkerDetectedEvent(Event):
    marker: LineColorMarker = LineColorMarker.NONE



# ============================================================================
# ORIGEM: software/shared/events/system_events.py
# ============================================================================
"""Eventos de controle de sistema (máquina de estados, comunicação, watchdog)."""
from dataclasses import dataclass



@dataclass(frozen=True, slots=True)
class StateChangedEvent(Event):
    previous_state: RobotState = RobotState.BOOT
    new_state: RobotState = RobotState.BOOT


@dataclass(frozen=True, slots=True)
class HeartbeatEvent(Event):
    origin: MessageOrigin = MessageOrigin.PI5


@dataclass(frozen=True, slots=True)
class WatchdogTriggeredEvent(Event):
    reason: str = ""


@dataclass(frozen=True, slots=True)
class CalibrationCompletedEvent(Event):
    module: str = ""
    success: bool = True



# ============================================================================
# ORIGEM: software/shared/messages/envelope.py
# ============================================================================
"""Envelope genérico de mensagem trocada entre Pi5 e Pi Zero."""
from dataclasses import dataclass, field
from typing import Any



@dataclass(slots=True)
class Message:
    """
    Envelope de mensagem do barramento Pi5 <-> Pi Zero.

    O campo ``payload`` é deliberadamente um dict genérico (e não um
    Command tipado) nesta camada de transporte: a tipagem específica
    do comando (ex.: MoveCommand) é responsabilidade de quem monta e
    de quem consome a mensagem - o envelope em si só precisa ser
    serializável (JSON-compatível) para atravessar o UART.
    """
    origin: MessageOrigin
    destination: MessageOrigin
    command: CommandType
    payload: dict[str, Any] = field(default_factory=dict)
    priority: MessagePriority = MessagePriority.NORMAL
    message_id: str = field(default_factory=lambda: generate_id("msg"))
    timestamp_ms: int = field(default_factory=wall_clock_timestamp_ms)

    def to_dict(self) -> dict[str, Any]:
        """Serializa para um dicionário JSON-compatível (consumido pelo serializer da Fase 1)."""
        return {
            "message_id": self.message_id,
            "timestamp_ms": self.timestamp_ms,
            "origin": self.origin.value,
            "destination": self.destination.value,
            "priority": int(self.priority),
            "command": self.command.name,
            "payload": self.payload,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Message":
        """Reconstrói um Message a partir do dicionário gerado por to_dict()."""
        return cls(
            origin=MessageOrigin(data["origin"]),
            destination=MessageOrigin(data["destination"]),
            command=CommandType[data["command"]],
            payload=data.get("payload", {}),
            priority=MessagePriority(data["priority"]),
            message_id=data["message_id"],
            timestamp_ms=data["timestamp_ms"],
        )



# ============================================================================
# ORIGEM: software/shared/messages/commands.py
# ============================================================================
"""
Comandos tipados de alto nível.

Estas dataclasses representam a INTENÇÃO de um comando, de forma
fortemente tipada; ao serem enviadas via barramento, são convertidas
para o payload (dict) do Message envelope através de
dataclasses.asdict(). Mantê-las tipadas evita que o Decision Engine
monte payloads "à mão" com chaves de dict propensas a erro de
digitação.
"""
from dataclasses import dataclass



@dataclass(frozen=True, slots=True)
class MoveCommand:
    """Comando de alto nível de movimento (cinemática de corpo rígido)."""
    linear_velocity_mm_s: float
    angular_velocity_rad_s: float


@dataclass(frozen=True, slots=True)
class MotorSpeedCommand:
    """Comando de baixo nível, direto a um canal de motor específico."""
    channel: MotorChannel
    speed_percent: float   # -100.0 (ré máxima) a 100.0 (frente máxima)


@dataclass(frozen=True, slots=True)
class ServoCommand:
    channel: ServoChannel
    angle_degrees: float


@dataclass(frozen=True, slots=True)
class GrabberCommand:
    action: GrabberState


@dataclass(frozen=True, slots=True)
class PidGainsCommand:
    """Atualização de ganhos do PID em tempo de execução (calibração rápida em competição)."""
    kp: float
    ki: float
    kd: float



# ============================================================================
# ORIGEM: communication/protocol/checksum.py
# ============================================================================
"""
Implementação de CRC-8 para verificação de integridade de quadros.

O polinômio selecionado é o CRC-8/CCITT (x^8 + x^4 + x^3 + x^2 + x^0,
representação: 0x07), sem reflexão de bits, valor inicial 0x00.

Motivação da escolha:
  1. Simplidade de hardware e software: opera LSB-to-MSB sem transposição
     de bits, tornando a tabela de lookup trivialmente verificável;
  2. Desempenho determinístico: a tabela precomputada de 256 entradas
     garante custo O(n) com constante mínima, compatível com o período
     de 10 ms do laço de controle a 100 Hz;
  3. Adequação ao payload: para blocos de até ~135 bytes, a distância de
     Hamming efetiva é d=4 (detecta todos os erros de 3 bits e todos os
     erros de burst de até 4 bits consecutivos).

Referência: Koopman, P. & Chakravarty, T. (2004). "Cyclic Redundancy Code
(CRC) Polynomial Selection For Embedded Networks". DSN 2004, pp. 145-154.

A tabela é gerada uma única vez na importação do módulo (eager init) e
compartilhada por todas as chamadas subsequentes — padrão Flyweight (GoF).
"""

_POLY: int = 0x07
_TABLE: list[int] = []

# Geração da tabela de lookup para CRC-8/CCITT
for _byte in range(256):
    _crc = _byte
    for _ in range(8):
        _crc = ((_crc << 1) ^ _POLY) & 0xFF if (_crc & 0x80) else (_crc << 1) & 0xFF
    _TABLE.append(_crc)

# Torna a tabela imutável após construção
_TABLE_IMMUTABLE: tuple[int, ...] = tuple(_TABLE)
del _TABLE, _byte, _crc  # remove variáveis temporárias do namespace


def compute_crc8(data: bytes) -> int:
    """
    Calcula o CRC-8/CCITT de um bloco de bytes.

    Args:
        data: Sequência de bytes sobre a qual o CRC será calculado.

    Returns:
        Valor CRC-8 no intervalo [0, 255].
    """
    crc: int = 0x00
    for byte in data:
        crc = _TABLE_IMMUTABLE[crc ^ byte]
    return crc


def verify_crc8(data: bytes, expected_crc: int) -> bool:
    """
    Verifica se o CRC calculado sobre ``data`` corresponde a ``expected_crc``.

    Returns:
        True se o CRC bate; False caso contrário (quadro corrompido).
    """
    return compute_crc8(data) == expected_crc



# ============================================================================
# ORIGEM: communication/protocol/framing.py
# ============================================================================
"""
Enquadramento HDLC-like com byte stuffing para comunicação UART.

Fundamentação teórica
---------------------
O protocolo HDLC (High-Level Data Link Control, ISO 13239) define um
mecanismo de delimitação de quadros baseado em bytes especiais de flag
(0x7E) e um algoritmo de transparência de dados (byte stuffing) que
garante que os flags nunca apareçam no conteúdo do quadro. A variante
aqui implementada segue a abordagem da RFC 1662 (PPP over HDLC-like
Framing), substituindo o bit-stuffing original do HDLC por byte-stuffing,
mais simples de implementar em software embarcado sem suporte a
aceleração de hardware para HDLC.

Formato do quadro no fio (wire format)
---------------------------------------
  ┌───────────┬────────────────────────────────────────────────┬─────────────┐
  │ START (1B)│ CONTEÚDO STUFFED = CRC8(1B)|LEN_HI(1B)|LEN_LO(1B)|PAYLOAD │ END (1B) │
  └───────────┴────────────────────────────────────────────────┴─────────────┘
  0x7E                                                                       0x7F

Byte stuffing
-------------
  Se qualquer byte do CONTEÚDO ∈ {0x7E, 0x7F, 0x7D}, ele é substituído por:
    [0x7D, byte XOR 0x20]
  Na recepção, ao encontrar 0x7D, o próximo byte é desescapado (XOR 0x20).

  O XOR com 0x20 é idêntico à especificação RFC 1662 e garante que os
  bytes escapados nunca colidam com os bytes especiais de flag.

CRC sobre o quê
---------------
  CRC8 = compute_crc8(LEN_HI || LEN_LO || PAYLOAD)
  O campo CRC8 protege tamanho + payload; o byte de CRC em si não está
  incluído no cálculo (pré-condição: se o CRC fosse calculado sobre si
  mesmo, o digest mudaria — impossível referencialmente).

FrameDecoder — máquina de estados
----------------------------------
  O decodificador é uma FSM de três estados (Harel, 1987):
    IDLE            → aguarda START_BYTE (0x7E)
    IN_FRAME        → acumula bytes; trata END_BYTE e ESCAPE_BYTE
    ESCAPE_PENDING  → próximo byte deve ser desescapado (XOR 0x20)

  O estado IDLE é o estado seguro: qualquer dado espúrio antes do
  START_BYTE é descartado silenciosamente, sem levantar exceção —
  comportamento essencial em uma linha UART que pode ter dados residuais
  após um reset ou perda de sincronismo.
"""

from enum import Enum, auto


# Importação tardia para evitar dependência circular entre protocol e exceptions
# (exceptions importa base.py que não depende de framing, mas o import relativo
#  atravessa o pacote communication que pode ser inicializado parcialmente)


# ---------------------------------------------------------------------------
# Codificador (lado de envio) — função pura, sem estado
# ---------------------------------------------------------------------------

def _stuff_bytes(data: bytes) -> bytes:
    """
    Aplica byte stuffing ao bloco ``data``.

    Complexidade temporal: O(n) no caso médio, O(2n) no pior caso
    (todos os bytes necessitam escape).
    """
    out = bytearray()
    for byte in data:
        if byte in (FRAME_START_BYTE, FRAME_END_BYTE, FRAME_ESCAPE_BYTE):
            out.append(FRAME_ESCAPE_BYTE)
            out.append(byte ^ 0x20)
        else:
            out.append(byte)
    return bytes(out)


def encode_frame(payload: bytes) -> bytes:
    """
    Encapsula ``payload`` em um quadro HDLC-like completo.

    Args:
        payload: Bytes brutos do payload (ex.: JSON serializado de um Message).

    Returns:
        Bytes prontos para transmissão no fio (incluindo START e END).
    """
    length = len(payload)
    len_hi = (length >> 8) & 0xFF
    len_lo = length & 0xFF
    header = bytes([len_hi, len_lo])
    crc = compute_crc8(header + payload)
    raw_content = bytes([crc, len_hi, len_lo]) + payload
    return bytes([FRAME_START_BYTE]) + _stuff_bytes(raw_content) + bytes([FRAME_END_BYTE])


# ---------------------------------------------------------------------------
# Decodificador stateful (lado de recepção)
# ---------------------------------------------------------------------------

class _DecoderState(Enum):
    IDLE = auto()
    IN_FRAME = auto()
    ESCAPE_PENDING = auto()


class FrameDecoder:
    """
    Decodificador de quadros HDLC-like com estado persistente entre chamadas.

    A natureza stateful é fundamental: bytes do UART chegam em chunks
    arbitrários (ex.: 1 byte por vez, ou 64 bytes por read()), sem garantia
    de alinhamento com as fronteiras dos quadros. O decodificador acumula
    bytes entre chamadas a ``feed()`` até que um quadro completo seja
    detectado.

    Thread-safety: uma instância NÃO é thread-safe por design — cada thread
    de recepção deve ter sua própria instância, ou o acesso deve ser
    serializado externamente.
    """

    __slots__ = ("_state", "_buffer")

    def __init__(self) -> None:
        self._state: _DecoderState = _DecoderState.IDLE
        self._buffer: bytearray = bytearray()

    def reset(self) -> None:
        """Reinicia o estado interno — útil após detecção de erro de sincronismo."""
        self._state = _DecoderState.IDLE
        self._buffer.clear()

    def feed(self, data: bytes) -> list[bytes]:
        """
        Processa um bloco de bytes brutos e retorna os payloads decodificados.

        Args:
            data: Bytes recebidos do transporte (pode ser parcial ou conter
                  múltiplos quadros).

        Returns:
            Lista de payloads (bytes) de quadros completos e válidos encontrados
            em ``data``. A lista estará vazia se nenhum quadro completo foi
            detectado ainda.

        Raises:
            FrameCorruptedException: Se um quadro completo for detectado mas
                falhar na verificação de CRC ou de tamanho.
        """
        results: list[bytes] = []
        for byte in data:
            result = self._process_byte(byte)
            if result is not None:
                results.append(result)
        return results

    def _process_byte(self, byte: int) -> bytes | None:
        """Processa um único byte na FSM. Retorna payload decodificado ou None."""
        if self._state is _DecoderState.IDLE:
            if byte == FRAME_START_BYTE:
                self._buffer = bytearray()
                self._state = _DecoderState.IN_FRAME

        elif self._state is _DecoderState.IN_FRAME:
            if byte == FRAME_START_BYTE:
                # Reinício de quadro: descarta o quadro incompleto anterior
                self._buffer = bytearray()
            elif byte == FRAME_END_BYTE:
                raw = bytes(self._buffer)
                self._buffer = bytearray()
                self._state = _DecoderState.IDLE
                return self._validate_and_extract(raw)
            elif byte == FRAME_ESCAPE_BYTE:
                self._state = _DecoderState.ESCAPE_PENDING
            else:
                self._buffer.append(byte)

        elif self._state is _DecoderState.ESCAPE_PENDING:
            self._buffer.append(byte ^ 0x20)
            self._state = _DecoderState.IN_FRAME

        return None

    def _validate_and_extract(self, raw: bytes) -> bytes:
        """
        Valida CRC e tamanho e extrai o payload de um buffer de quadro bruto.

        Raises:
            FrameCorruptedException: Se CRC ou tamanho forem inválidos.
        """
        if len(raw) < 3:
            raise FrameCorruptedException(
                "Quadro muito curto para conter cabeçalho (CRC+LEN)",
                context={"bytes_recebidos": len(raw)},
            )

        stored_crc: int = raw[0]
        length: int = (raw[1] << 8) | raw[2]
        payload: bytes = raw[3:]

        if len(payload) != length:
            raise FrameCorruptedException(
                "Comprimento declarado diverge do payload real",
                context={"declarado": length, "real": len(payload)},
            )

        computed_crc = compute_crc8(raw[1:3] + payload)
        if computed_crc != stored_crc:
            raise FrameCorruptedException(
                "Falha na verificação de CRC-8",
                context={"esperado": f"0x{stored_crc:02X}", "calculado": f"0x{computed_crc:02X}"},
            )

        return payload



# ============================================================================
# ORIGEM: communication/protocol/base_transport.py
# ============================================================================
"""
Interface abstrata para transportes físicos de comunicação.

Distinção de propósito
----------------------
Esta ABC define o CONTRATO DE TRANSPORTE, não o protocolo de mensagens.
Um transporte é responsável apenas por mover blocos de bytes brutos de
um ponto A para um ponto B com garantias de:
  - delimitação de mensagem (um send → um receive, sem fragmentação visível
    para o chamador);
  - ordering FIFO (a ordem de envio é preservada na recepção).

O enquadramento (framing, checksum) é tratado INTERNAMENTE pelo transporte
concreto, de modo que o chamador opera sempre com payloads decodificados.
Esta decisão de design segue o princípio de Separação de Interesses (SoC):
os módulos de nível superior (serializer, message_bus) nunca precisam
conhecer os bytes de flag ou o CRC — apenas os dados que fazem sentido
para a aplicação.

Implementações concretas previstas
------------------------------------
  - UARTTransport  → comunicação Pi5 ↔ Pi Zero (link principal)
  - LoopbackTransport → testes de integração sem hardware
  - I2CTransport   → sensores I²C (VL53L0X, TCS34725, HuskyLens)
  - SPITransport   → periféricos SPI (uso futuro)
"""

from abc import ABC, abstractmethod


class ITransport(ABC):
    """
    Contrato de transporte orientado a mensagens.

    Cada chamada a ``send(payload)`` corresponde a exatamente uma mensagem
    delimitada que pode ser recuperada por uma única chamada a ``receive()``,
    independente da camada física subjacente (byte-stream no caso do UART).
    """

    @abstractmethod
    def connect(self) -> None:
        """
        Abre a conexão com o dispositivo físico.

        Deve ser idempotente: chamar connect() em uma conexão já aberta
        não deve levantar exceção nem produzir efeitos colaterais.
        """

    @abstractmethod
    def disconnect(self) -> None:
        """
        Encerra a conexão de forma ordenada.

        Deve ser idempotente e segura para chamada em qualquer estado,
        inclusive dentro do handler de EmergencyStopException.
        """

    @property
    @abstractmethod
    def is_connected(self) -> bool:
        """True se a conexão física está ativa e operacional."""

    @abstractmethod
    def send(self, payload: bytes) -> None:
        """
        Transmite ``payload`` como uma mensagem atômica.

        O transporte aplica framing internamente (encode_frame). O chamador
        NÃO deve pré-enquadrar os dados.

        Args:
            payload: Bytes brutos da mensagem (ex.: JSON serializado).

        Raises:
            CommunicationException: Se o transporte não estiver conectado ou
                a transmissão falhar.
        """

    @abstractmethod
    def receive(self, timeout_ms: int = 1000) -> bytes | None:
        """
        Aguarda e retorna o payload de uma mensagem.

        O transporte remove o framing internamente (FrameDecoder). O payload
        retornado é o conteúdo bruto sem flags nem CRC.

        Args:
            timeout_ms: Tempo máximo de espera em milissegundos. Zero significa
                retorno imediato (non-blocking).

        Returns:
            Bytes do payload se uma mensagem completa estiver disponível;
            None se o timeout expirar sem dados.

        Raises:
            FrameCorruptedException: Se o quadro recebido falhar no CRC.
            CommunicationException: Se o transporte não estiver conectado.
        """



# ============================================================================
# ORIGEM: communication/protocol/topics.py
# ============================================================================
"""
Registro centralizado de tópicos do barramento de mensagens.

Fundamentação
-------------
Em um sistema Publish-Subscribe (Eugster et al., 2003), os tópicos são o
mecanismo de filtragem que desacopla produtores de consumidores. Mantê-los
como constantes de string em um único módulo (em vez de strings literais
espalhadas pelo código) provê:

  1. Verificação estática: IDEs e linters detectam referências inválidas a
     atributos da classe Topics antes da execução;
  2. Refatoração segura: renomear Topics.HEARTBEAT atualiza todas as
     referências; alterar a string literal em um lugar quebraria apenas as
     subscrições que usavam aquela string;
  3. Discoverability: um desenvolvedor que queira conhecer todos os eventos
     do sistema tem um único ponto de referência.

Convenção de nomenclatura
--------------------------
  Os tópicos são strings em snake_case minúsculo, pois são comparados
  via igualdade de string no InMemoryMessageBus. Usar a constante em vez
  da string diretamente elimina erros de digitação (ex.: "heartbeet").
"""


class Topics:
    """Namespace de constantes de tópicos do barramento interno."""

    # --- Comunicação e saúde do sistema ---
    HEARTBEAT: str = "heartbeat"
    SENSOR_TELEMETRY: str = "sensor_telemetry"
    WATCHDOG_TRIGGERED: str = "watchdog_triggered"
    SYSTEM_ERROR: str = "system_error"

    # --- Ciclo de vida da missão ---
    STATE_CHANGE: str = "state_change"
    CALIBRATION: str = "calibration"
    MISSION_START: str = "mission_start"
    MISSION_ABORT: str = "mission_abort"

    # --- Percepção ---
    LINE_LOST: str = "line_lost"
    OBSTACLE_DETECTED: str = "obstacle_detected"
    VICTIM_DETECTED: str = "victim_detected"
    COLOR_MARKER_DETECTED: str = "color_marker_detected"
    SENSOR_READING: str = "sensor_reading"

    # --- Atuação (comandos Pi5 → Pi Zero) ---
    MOTOR_COMMAND: str = "motor_command"
    SERVO_COMMAND: str = "servo_command"
    GRABBER_COMMAND: str = "grabber_command"
    PID_GAINS_UPDATE: str = "pid_gains_update"
    EMERGENCY_STOP: str = "emergency_stop"

    # --- Telemetria e diagnósticos ---
    TELEMETRY: str = "telemetry"
    DIAGNOSTICS: str = "diagnostics"



# ============================================================================
# ORIGEM: communication/serializer/message_serializer.py
# ============================================================================
"""
Serialização e deserialização de mensagens (Message ↔ bytes JSON).

Escolha de JSON como formato de serialização
---------------------------------------------
JSON (RFC 8259) foi selecionado em detrimento de formatos binários
(MessagePack, Protocol Buffers, CBOR) pelos seguintes motivos:

  1. Legibilidade humana: fundamental durante depuração em bancada e
     análise pós-competição dos logs de telemetria (basta abrir o log);
  2. Sem geração de código: Protobuf e similares exigem um compilador e
     arquivos .proto — adicionar um campo à mensagem requer regenerar
     stubs, inviável durante ajustes rápidos em competição;
  3. Suporte nativo em Python: ``json`` é módulo da biblioteca padrão,
     sem dependências externas a instalar no Pi Zero;
  4. Tamanho aceitável: o payload JSON típico de um Message (~226 bytes)
     cabe confortavelmente em um quadro UART a 115200 bps em <20 ms,
     muito abaixo do período de ciclo de controle (10 ms).

O trade-off de desempenho (JSON vs. MessagePack: ~2-4× mais lento na
serialização) é irrelevante no contexto do laço de comunicação a 20 Hz
entre Pi5 e Pi Zero — a serialização consome <<1% do tempo de CPU.

Codificação de caracteres
--------------------------
UTF-8 é mandatório (RFC 8259, seção 8.1). O campo ``ensure_ascii=True``
(default) garante que a representação JSON seja 7-bit ASCII pura, evitando
problemas de interpretação de codificação nos dois extremos da UART.
"""

import json



class MessageSerializer:
    """
    Converte Message ↔ bytes JSON de forma bidirecional.

    Stateless por design: pode ser compartilhada por múltiplos threads sem
    necessidade de locking.
    """

    __slots__ = ()

    def serialize(self, message: Message) -> bytes:
        """
        Serializa um ``Message`` para bytes JSON.

        Args:
            message: Instância de Message a serializar.

        Returns:
            Bytes UTF-8 da representação JSON do envelope.

        Raises:
            CommunicationException: Se a serialização falhar (ex.: payload
                contém tipos não-serializáveis em JSON).
        """
        try:
            return json.dumps(message.to_dict(), ensure_ascii=True, separators=(",", ":")).encode(
                "ascii"
            )
        except (TypeError, ValueError) as exc:
            raise CommunicationException(
                "Falha ao serializar Message para JSON",
                context={"command": message.command.name, "erro": str(exc)},
            ) from exc

    def deserialize(self, data: bytes) -> Message:
        """
        Reconstrói um ``Message`` a partir de bytes JSON.

        Args:
            data: Bytes UTF-8/ASCII contendo JSON de um envelope de Message.

        Returns:
            Instância de Message reconstruída.

        Raises:
            CommunicationException: Se os bytes não forem JSON válido ou o
                dicionário não corresponder ao esquema de Message.
        """
        try:
            d = json.loads(data.decode("ascii"))
            return Message.from_dict(d)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise CommunicationException(
                "Bytes recebidos não são JSON UTF-8/ASCII válido",
                context={"primeiros_bytes": data[:32].hex(), "erro": str(exc)},
            ) from exc
        except (KeyError, ValueError) as exc:
            raise CommunicationException(
                "JSON recebido não corresponde ao esquema de Message",
                context={"erro": str(exc)},
            ) from exc



# ============================================================================
# ORIGEM: communication/serializer/message_stream_decoder.py
# ============================================================================
"""
Decodificador de fluxo de bytes brutos para Message.

Composição por cadeia de responsabilidade
-----------------------------------------
MessageStreamDecoder combina FrameDecoder e MessageSerializer em uma
única fachada (padrão Facade, GoF), seguindo o princípio da Cadeia de
Responsabilidade (Chain of Responsibility):

  bytes brutos → FrameDecoder → payload bytes → MessageSerializer → Message

Esta composição é particularmente útil em dois contextos:
  1. Análise forense de dumps de UART (capturado com um analisador lógico
     ou um tee de bytes) — o caller alimenta os bytes capturados e recebe
     Messages já reconstruídas;
  2. Testes unitários do pipeline completo sem precisar instanciar um
     UARTTransport real.

Statefulness
------------
O FrameDecoder interno é stateful (persiste entre chamadas a feed()).
A instância de MessageStreamDecoder deve, portanto, ter escopo de vida
equivalente à sessão de comunicação — não deve ser criada por chamada.
"""



class MessageStreamDecoder:
    """
    Pipeline stateful: bytes brutos → lista de Messages.

    Uso típico:
        decoder = MessageStreamDecoder()
        # Em um loop de recepção:
        messages = decoder.feed(raw_bytes_from_uart)
        for msg in messages:
            process(msg)
    """

    __slots__ = ("_frame_decoder", "_serializer", "_error_count")

    def __init__(self) -> None:
        self._frame_decoder = FrameDecoder()
        self._serializer = MessageSerializer()
        self._error_count: int = 0

    @property
    def error_count(self) -> int:
        """Número acumulado de erros de framing/deserialização desde a criação."""
        return self._error_count

    def feed(self, data: bytes) -> list[Message]:
        """
        Processa bytes brutos e retorna todas as Messages completamente
        decodificadas encontradas em ``data``.

        Frames corrompidos são descartados (com incremento de ``error_count``);
        o decodificador prossegue buscando o próximo START_BYTE, o que
        garante recuperação automática após perda de sincronismo — padrão
        conhecido como "resync on error" em protocolos de comunicação serial.

        Args:
            data: Chunk de bytes recebido do transporte (tamanho arbitrário).

        Returns:
            Lista (possivelmente vazia) de Messages completamente decodificadas.
        """
        messages: list[Message] = []
        try:
            payloads = self._frame_decoder.feed(data)
        except FrameCorruptedException:
            self._error_count += 1
            return messages

        for payload in payloads:
            try:
                msg = self._serializer.deserialize(payload)
                messages.append(msg)
            except CommunicationException:
                self._error_count += 1

        return messages

    def reset(self) -> None:
        """Reinicia o estado interno (FrameDecoder + contador de erros)."""
        self._frame_decoder.reset()
        self._error_count = 0



# ============================================================================
# ORIGEM: communication/message_bus/in_memory_bus.py
# ============================================================================
"""
Barramento de mensagens em memória — implementação do padrão Publish-Subscribe.

Fundamentação teórica
---------------------
O padrão Publish-Subscribe (Pub/Sub) é uma forma de comunicação assíncrona
entre componentes desacoplados (Eugster et al., 2003, "The Many Faces of
Publish/Subscribe"). As propriedades de desacoplamento são:

  1. Desacoplamento espacial: publicadores e assinantes não se referenciam
     diretamente — um módulo de visão que detecta uma vítima publica em
     Topics.VICTIM_DETECTED sem saber quais módulos (rescue, decision_engine)
     estão inscritos;
  2. Desacoplamento temporal: publicador e assinante não precisam estar
     "vivos" simultaneamente (em sistemas com fila persistente); nesta
     implementação em memória, o desacoplamento temporal não se aplica, mas
     o desacoplamento espacial e de sincronismo (assíncrono) são preservados;
  3. Desacoplamento de sincronismo: o publicador não aguarda o retorno dos
     assinantes — todos os callbacks são invocados na thread do publicador,
     mas o publicador não conhece o tempo de processamento deles.

Thread-safety
--------------
A implementação usa threading.RLock (reentrante) em vez de threading.Lock
pelos seguintes motivos:
  1. Um callback de assinante pode, no seu corpo, publicar um novo evento
     no mesmo bus (ex.: StateChangedEvent disparando um HeartbeatEvent).
     Com Lock simples, isso causaria deadlock; RLock permite reentrada na
     mesma thread;
  2. O snapshot da lista de callbacks é feito DENTRO do lock, mas os
     callbacks são invocados FORA do lock — evita que um callback lento
     bloqueie outros publicadores em threads diferentes.

Limitações conhecidas desta implementação
------------------------------------------
  - Callbacks lentos bloqueiam a thread publicadora (sem fila assíncrona);
    para o laço de controle, callbacks devem ser O(1) ou delegados a threads;
  - Sem persistência: eventos publicados antes de uma subscrição são perdidos
    (fire-and-forget); adequado para o contexto da aplicação (telemetria
    em tempo real), não adequado para garantias de entrega at-least-once.

Referência: Eugster, P.T. et al. (2003). "The Many Faces of Publish/Subscribe".
ACM Computing Surveys, 35(2), 114-131.
"""

import threading
from collections import defaultdict
from typing import Any, Callable


EventCallback = Callable[[Any], None]


class InMemoryMessageBus:
    """
    Barramento Pub/Sub em memória, thread-safe.

    Ciclo de vida esperado: uma instância por nó (Pi5 ou Pi Zero),
    compartilhada por todos os módulos do mesmo processo.
    """

    def __init__(self) -> None:
        # defaultdict evita verificação manual de key-exists antes de append
        self._subscribers: dict[str, list[EventCallback]] = defaultdict(list)
        # RLock: suporta reentrada na mesma thread (callback → publish → callback)
        self._lock = threading.RLock()

    def subscribe(self, topic: str, callback: EventCallback) -> None:
        """
        Registra ``callback`` para receber eventos publicados em ``topic``.

        É idempotente: registrar o mesmo callback no mesmo tópico mais de
        uma vez não duplica as invocações.

        Args:
            topic: Nome do tópico (use constantes de Topics para evitar typos).
            callback: Callable(evento) invocado na thread do publicador.
        """
        with self._lock:
            if callback not in self._subscribers[topic]:
                self._subscribers[topic].append(callback)

    def unsubscribe(self, topic: str, callback: EventCallback) -> None:
        """
        Remove ``callback`` do tópico.

        É seguro chamar mesmo que o callback não esteja registrado.
        """
        with self._lock:
            try:
                self._subscribers[topic].remove(callback)
            except ValueError:
                pass

    def publish(self, topic: str, event: Any) -> None:
        """
        Publica ``event`` em ``topic``, notificando todos os assinantes.

        Os callbacks são invocados sequencialmente na thread chamadora.
        Exceções em callbacks individuais são silenciadas para garantir
        que um assinante com bug não impeça outros de receber o evento
        (princípio do isolamento de falhas entre subsistemas). Na Fase 2
        (logging), estas exceções serão registradas em vez de silenciadas.

        Args:
            topic: Nome do tópico.
            event: Objeto de evento (normalmente subclasse de Event).
        """
        with self._lock:
            callbacks = list(self._subscribers[topic])  # snapshot atômico

        # Callbacks invocados FORA do lock para evitar deadlock com RLock
        for callback in callbacks:
            try:
                callback(event)
            except Exception:
                # Fase 2: logger.error("Exceção em callback de assinante", topic=topic, exc=exc)
                pass

    def topic_has_subscribers(self, topic: str) -> bool:
        """Retorna True se houver ao menos um assinante registrado em ``topic``."""
        with self._lock:
            return bool(self._subscribers.get(topic))

    def clear(self, topic: str | None = None) -> None:
        """
        Remove assinantes.

        Args:
            topic: Se fornecido, limpa apenas este tópico; se None, limpa todos.
        """
        with self._lock:
            if topic is None:
                self._subscribers.clear()
            else:
                self._subscribers[topic].clear()

    def subscriber_count(self, topic: str) -> int:
        """Retorna o número de assinantes registrados em ``topic``."""
        with self._lock:
            return len(self._subscribers.get(topic, []))



# ============================================================================
# ORIGEM: communication/heartbeat/heartbeat_emitter.py
# ============================================================================
"""
Emissor de heartbeat periódico para detecção de vida entre os SBCs.

Fundamentação: protocolo de heartbeat
--------------------------------------
O mecanismo de heartbeat é uma forma de detecção de falha por timeout
(failure detector) classificado por Chandra & Toueg (1996) como um
detector de falha não-confiável da classe ◇S (eventually strong):
  - Completeness: se um processo falha, eventualmente o monitor detectará;
  - Accuracy: pode haver falsos-positivos transitórios (jitter de rede/UART).

Para sistemas de robótica autônoma, um heartbeat a 10 Hz (100 ms) com
watchdog a 500 ms oferece:
  - Margem de 5 heartbeats ausentes antes de acionar o fail-safe;
  - Reação ao fail-safe em ≤ 500 ms após falha real → com EMERGENCY_STOP_REACTION_MS
    (50 ms), o tempo total desde falha até motores parados é ≤ 550 ms;
  - Taxa de geração de tráfego: ~200 bytes/s (bem abaixo da capacidade
    de 115200 bps do UART ≈ 11520 bytes/s).

Implementação com threading.Event
-----------------------------------
O padrão ``while not stop_event.wait(interval_s)`` é preferível a
``time.sleep(interval_s)`` porque:
  1. ``Event.wait()`` retorna imediatamente quando o evento é setado,
     ao contrário de ``sleep()`` que dorme até o fim do intervalo;
  2. Permite que ``stop()`` retorne em no máximo ``interval_s`` segundos,
     em vez de aguardar o ``sleep()`` expirar.

Referência: Chandra, T.D. & Toueg, S. (1996). "Unreliable failure detectors
for reliable distributed systems". JACM, 43(2), 225-267.
"""

import threading
from typing import TYPE_CHECKING


class HeartbeatEmitter:
    """
    Publica HeartbeatEvent no barramento de mensagens em intervalos regulares.

    A thread interna é marcada como daemon=True: é encerrada automaticamente
    quando a thread principal termina, sem necessidade de stop() explícito
    em cenários de shutdown abrupto (ex.: KeyboardInterrupt em competição).
    """

    __slots__ = (
        "_bus",
        "_origin",
        "_interval_s",
        "_stop_event",
        "_thread",
        "_send_fn",
    )

    def __init__(
        self,
        bus: "IMessageBus",
        origin: MessageOrigin,
        interval_ms: int = 100,
        send_fn=None,
    ) -> None:
        """
        Args:
            bus: Barramento de mensagens onde os HeartbeatEvents serão publicados
                (usado apenas quando ``send_fn`` é None — ver nota abaixo).
            origin: Identifica qual SBC está emitindo (PI5 ou PI_ZERO).
            interval_ms: Intervalo entre heartbeats em milissegundos.
            send_fn: Callable[[Message], None] opcional que envia o heartbeat
                através do transporte físico (tipicamente Pi5Bridge.send_to_pi5).

        Nota de correção arquitetural
        -------------------------------
        Quando ``send_fn`` é fornecido, o heartbeat é serializado como uma
        Message(command=CommandType.HEARTBEAT) e transmitido pela rede,
        NÃO publicado no barramento local. Esta distinção é essencial:
        publicar localmente em Topics.HEARTBEAT faria o HeartbeatMonitor
        do MESMO nó (que deveria vigiar a chegada do heartbeat REMOTO)
        resetar seu contador com o próprio pulso local — mascarando
        silenciosamente uma queda real de comunicação com o outro SBC,
        pois o nó sempre "ouviria" seu próprio heartbeat mesmo com o
        enlace físico rompido.

        Quando ``send_fn`` é None (comportamento legado, usado em testes
        de integração de processo único — Fase 1), o heartbeat é publicado
        localmente, preservando a compatibilidade com testes existentes
        que simulam os dois heartbeats no mesmo barramento em memória.
        """
        self._bus = bus
        self._origin = origin
        self._interval_s: float = interval_ms / 1000.0
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._send_fn = send_fn

    def start(self) -> None:
        """Inicia a thread de emissão de heartbeat. Idempotente."""
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run,
            daemon=True,
            name=f"HeartbeatEmitter-{self._origin.name}",
        )
        self._thread.start()

    def stop(self) -> None:
        """
        Para a emissão de heartbeat e aguarda a thread encerrar.

        Garante que a thread termine em no máximo interval_ms + margem antes
        de retornar, permitindo desligamento ordenado.
        """
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=self._interval_s * 3)
            self._thread = None

    @property
    def is_running(self) -> bool:
        """True se a thread de emissão está ativa."""
        return self._thread is not None and self._thread.is_alive()

    def _run(self) -> None:
        """Loop principal da thread de emissão."""
        while not self._stop_event.wait(self._interval_s):
            if self._send_fn is not None:
                self._send_over_network()
            else:
                event = HeartbeatEvent(
                    source=f"heartbeat.emitter.{self._origin.name.lower()}",
                    origin=self._origin,
                )
                self._bus.publish(Topics.HEARTBEAT, event)

    def _send_over_network(self) -> None:
        """Constrói e envia um Message(HEARTBEAT) através do transporte físico."""

        destination = (
            MessageOrigin.PI5 if self._origin == MessageOrigin.PI_ZERO
            else MessageOrigin.PI_ZERO
        )
        msg = Message(
            origin=self._origin,
            destination=destination,
            command=CommandType.HEARTBEAT,
            priority=MessagePriority.CRITICAL,
        )
        self._send_fn(msg)



# ============================================================================
# ORIGEM: communication/heartbeat/heartbeat_monitor.py
# ============================================================================
"""
Monitor de heartbeat — detector de falha por timeout (watchdog).

Relação com o regulamento OBR
------------------------------
O regulamento de Resgate Nível 2 exige autonomia total. Qualquer falha
de comunicação entre Pi5 (camada deliberativa) e Pi Zero (camada reativa)
deve resultar em PARADA SEGURA, não em comportamento indefinido. O
HeartbeatMonitor implementa esta garantia ao disparar WatchdogTriggeredEvent
quando o período de silêncio do Pi5 excede WATCHDOG_TIMEOUT_MS, sinalizando
para o watchdog (Fase 2) que deve acionar EmergencyStopException.

Padrão de detecção de timeout
------------------------------
A thread de monitoramento usa polling a 0.5 × timeout_ms:
  - frequência de polling = 2 / timeout_s → detecta timeout em no máximo
    1.5 × timeout_ms após a última mensagem (pior caso: acabou de checar
    e o período de silêncio recomeça);
  - Após disparar o watchdog, o last_heartbeat_ms é resetado para o
    momento atual para evitar flood de WatchdogTriggeredEvent (rate limiting
    intrínseco de 1 evento por timeout_ms no pior caso).

Concorrência
------------
O campo ``_last_heartbeat_ms`` é atualizado tanto pela callback do barramento
(thread do publicador) quanto pela leitura na thread de monitoramento.
Em CPython, a leitura/escrita de um inteiro é atômica no nível do bytecode
(GIL protege operações simples); porém, para corretude em implementações
alternativas de Python (PyPy, Jython), usamos threading.Lock explícito.
"""

import threading
from typing import TYPE_CHECKING


class HeartbeatMonitor:
    """
    Monitora a chegada de HeartbeatEvent no barramento e dispara
    WatchdogTriggeredEvent caso o intervalo exceda ``timeout_ms``.
    """

    __slots__ = (
        "_bus",
        "_timeout_ms",
        "_last_heartbeat_ms",
        "_lock",
        "_stop_event",
        "_thread",
    )

    def __init__(self, bus: "IMessageBus", timeout_ms: int = 500) -> None:
        """
        Args:
            bus: Barramento de mensagens a monitorar.
            timeout_ms: Tempo máximo tolerado sem heartbeat antes do watchdog.
        """
        self._bus = bus
        self._timeout_ms = timeout_ms
        self._last_heartbeat_ms: int = monotonic_timestamp_ms()
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        """Inicia o monitoramento. Idempotente."""
        with self._lock:
            self._last_heartbeat_ms = monotonic_timestamp_ms()
        self._bus.subscribe(Topics.HEARTBEAT, self._on_heartbeat)
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run,
            daemon=True,
            name="HeartbeatMonitor",
        )
        self._thread.start()

    def stop(self) -> None:
        """Para o monitoramento e cancela a subscrição no barramento."""
        self._bus.unsubscribe(Topics.HEARTBEAT, self._on_heartbeat)
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=(self._timeout_ms / 1000.0) * 3)
            self._thread = None

    def notify_heartbeat(self) -> None:
        """
        Registra recebimento externo de heartbeat (ex.: via transport UART,
        sem passar pelo barramento interno).

        Permite integrar o monitor com uma camada de transporte que recebe
        heartbeats do outro SBC sem publicá-los localmente no bus.
        """
        with self._lock:
            self._last_heartbeat_ms = monotonic_timestamp_ms()

    @property
    def time_since_last_heartbeat_ms(self) -> int:
        """Millisegundos decorridos desde o último heartbeat."""
        with self._lock:
            return monotonic_timestamp_ms() - self._last_heartbeat_ms

    def _on_heartbeat(self, event: HeartbeatEvent) -> None:
        """Callback invocado pelo barramento ao receber um HeartbeatEvent."""
        with self._lock:
            self._last_heartbeat_ms = monotonic_timestamp_ms()

    def _run(self) -> None:
        """Loop de monitoramento: verifica timeout a cada timeout_ms / 2."""
        check_interval_s: float = self._timeout_ms / 2000.0
        while not self._stop_event.wait(check_interval_s):
            elapsed_ms = self.time_since_last_heartbeat_ms
            if elapsed_ms > self._timeout_ms:
                event = WatchdogTriggeredEvent(
                    source="heartbeat.monitor",
                    reason=(
                        f"Heartbeat ausente há {elapsed_ms} ms "
                        f"(limite configurado: {self._timeout_ms} ms)"
                    ),
                )
                self._bus.publish(Topics.WATCHDOG_TRIGGERED, event)
                # Rate limiting: reseta o contador para evitar flood de eventos
                with self._lock:
                    self._last_heartbeat_ms = monotonic_timestamp_ms()



# ============================================================================
# ORIGEM: communication/uart/loopback_transport.py
# ============================================================================
"""
Transporte de loopback em memória — substituto do UART para testes sem hardware.

Padrão de projeto: Test Double / Proxy
---------------------------------------
O LoopbackTransport é um Test Double da categoria Stub/Fake (Meszaros, 2007):
não é um Mock (não verifica interações), mas uma implementação funcional
completa que substitui o UARTTransport em ambientes sem hardware. A
semântica é idêntica ao UART real:
  - Framing/deframing interno via encode_frame / FrameDecoder;
  - Interface send(payload)/receive() com tipos idênticos;
  - Blocking receive() com timeout idêntico ao UART.

Diferença crítica do UART: o LoopbackTransport é SÍNCRONO (o send() de
A torna o dado disponível imediatamente em B, sem propagação assíncrona
via thread). Isso é DESEJÁVEL para testes determinísticos — não há race
conditions dependentes de scheduler de threads.

Criação de par (factory method)
---------------------------------
O classmethod ``create_pair()`` implementa o padrão Factory Method e é
a única forma recomendada de instanciar LoopbackTransports, pois garante
o cruzamento correto das filas (o que A envia, B recebe, e vice-versa)
sem expor a estrutura interna de filas.

    pi5, pi_zero = LoopbackTransport.create_pair()
    pi5.connect()
    pi_zero.connect()
    pi5.send(b"payload")
    assert pi_zero.receive() == b"payload"

Referência: Meszaros, G. (2007). xUnit Test Patterns. Addison-Wesley.
"""

import queue



class LoopbackTransport(ITransport):
    """
    Transporte bidirecional em memória para testes de integração
    determinísticos e independentes de hardware.
    """

    __slots__ = ("_tx_queue", "_rx_queue", "_decoder", "_connected")

    def __init__(self) -> None:
        self._tx_queue: queue.Queue[bytes] = queue.Queue()
        self._rx_queue: queue.Queue[bytes] = queue.Queue()
        self._decoder = FrameDecoder()
        self._connected: bool = False

    @classmethod
    def create_pair(cls) -> tuple["LoopbackTransport", "LoopbackTransport"]:
        """
        Cria dois transportes mutuamente conectados.

        O que a instância A envia, a instância B recebe — e vice-versa —
        através do cruzamento de filas:
            A._tx_queue == B._rx_queue
            B._tx_queue == A._rx_queue

        Returns:
            Par (a, b) de LoopbackTransports já configurados para comunicação
            bidirecional. Ainda requer connect() em ambos antes do uso.
        """
        a = cls()
        b = cls()
        b._rx_queue = a._tx_queue
        a._rx_queue = b._tx_queue
        return a, b

    def connect(self) -> None:
        """Marca o transporte como conectado. Idempotente."""
        self._connected = True

    def disconnect(self) -> None:
        """Desconecta e limpa o buffer de recepção."""
        self._connected = False

    @property
    def is_connected(self) -> bool:
        return self._connected

    def send(self, payload: bytes) -> None:
        """
        Enquadra ``payload`` e coloca o quadro na fila de transmissão,
        que é a fila de recepção do par.

        Args:
            payload: Bytes brutos do payload (sem framing).

        Raises:
            CommunicationException: Se o transporte não estiver conectado.
        """
        if not self._connected:
            raise CommunicationException(
                "LoopbackTransport: tentativa de envio sem conexão ativa"
            )
        frame = encode_frame(payload)
        self._tx_queue.put(frame)

    def receive(self, timeout_ms: int = 1000) -> bytes | None:
        """
        Aguarda e retorna o payload de uma mensagem.

        Retira um quadro completo da fila de recepção, decodifica o framing
        e retorna o payload bruto.

        Args:
            timeout_ms: Tempo máximo de espera. Zero = não bloqueante.

        Returns:
            Payload decodificado, ou None se o timeout expirar.
        """
        if not self._connected:
            raise CommunicationException(
                "LoopbackTransport: tentativa de recepção sem conexão ativa"
            )
        try:
            timeout_s = timeout_ms / 1000.0 if timeout_ms > 0 else None
            frame = self._rx_queue.get(timeout=timeout_s)
        except queue.Empty:
            return None

        # Decodifica o quadro usando um FrameDecoder fresco para este quadro
        # (o LoopbackTransport sempre recebe quadros completos — sem fragmentação)
        decoder = FrameDecoder()
        payloads = decoder.feed(frame)
        return payloads[0] if payloads else None



# ============================================================================
# ORIGEM: communication/uart/uart_transport.py
# ============================================================================
"""
Transporte UART para comunicação Pi5 ↔ Pi Zero 2W.

Configuração do hardware no Raspberry Pi
------------------------------------------
Para usar este transporte em producção, é necessário:
  Pi 5  → habilitar /dev/ttyAMA0 via ``raspi-config`` → Interface Options
           → Serial Port → disable shell over serial, enable hardware;
  Pi Zero 2W → habilitar /dev/serial0 (alias para /dev/ttyS0 ou ttyAMA0
               dependendo da revisão); adicionar ``enable_uart=1`` em /boot/config.txt.

Arquitetura do UARTTransport
------------------------------
O transporte tem dois planos de operação:

  1. Plano de transmissão (thread chamadora de send()):
     payload → encode_frame() → serial.write() — síncrono e simples.

  2. Plano de recepção (thread daemon de background):
     serial.read(chunk) → FrameDecoder.feed() → payloads em _rx_queue.
     A thread lê em chunks de até CHUNK_SIZE bytes para balancear latência
     (chunks menores → menor latência) e overhead de syscall (chunks maiores
     → menos chamadas read()). O valor de 128 bytes é um compromisso:
     a 115200 bps, 128 bytes chegam em ~11 ms, muito abaixo do período de
     ciclo de controle de 10 ms apenas quando combinados com timeout=0.01s
     no pyserial (retorno imediato se menos que 128 bytes disponíveis).

Thread-safety de send() vs. receive()
---------------------------------------
  - send() é chamado pela thread do Decision Engine / Pi5 → serial.write()
    é thread-safe no pyserial (lock interno);
  - receive() lê de _rx_queue (thread-safe por ser Queue);
  - FrameDecoder na thread de background tem acesso exclusivo → sem lock.
"""

import queue
import threading


try:
    import serial as _pyserial  # type: ignore[import-untyped]
    _PYSERIAL_AVAILABLE = True
except ImportError:
    _PYSERIAL_AVAILABLE = False

_CHUNK_SIZE = 128  # bytes por leitura na thread de background


class UARTTransport(ITransport):
    """
    Transporte UART baseado em pyserial com thread de recepção em background.

    Uso:
        transport = UARTTransport(port="/dev/ttyAMA0", baud_rate=115200)
        transport.connect()
        transport.send(b"payload")
        data = transport.receive(timeout_ms=300)
        transport.disconnect()
    """

    __slots__ = (
        "_port",
        "_baud_rate",
        "_serial",
        "_rx_queue",
        "_decoder",
        "_rx_thread",
        "_stop_rx",
    )

    def __init__(self, port: str, baud_rate: int = 115200) -> None:
        if not _PYSERIAL_AVAILABLE:
            raise CommunicationException(
                "pyserial não está instalado. Execute: pip install pyserial",
                context={"porta": port},
            )
        self._port = port
        self._baud_rate = baud_rate
        self._serial: "_pyserial.Serial | None" = None
        self._rx_queue: queue.Queue[bytes] = queue.Queue()
        self._decoder = FrameDecoder()
        self._rx_thread: threading.Thread | None = None
        self._stop_rx = threading.Event()

    def connect(self) -> None:
        """
        Abre a porta serial e inicia a thread de recepção.

        Raises:
            CommunicationException: Se a porta não puder ser aberta.
        """
        if self._serial is not None and self._serial.is_open:
            return
        try:
            self._serial = _pyserial.Serial(
                port=self._port,
                baudrate=self._baud_rate,
                timeout=0.01,     # 10 ms: retorno rápido para polling não-bloqueante
                write_timeout=1.0,
            )
        except Exception as exc:
            raise CommunicationException(
                f"Falha ao abrir porta UART '{self._port}'",
                context={"baud_rate": self._baud_rate, "erro": str(exc)},
            ) from exc

        self._decoder.reset()
        self._stop_rx.clear()
        self._rx_thread = threading.Thread(
            target=self._receive_loop,
            daemon=True,
            name=f"UARTReceiver-{self._port}",
        )
        self._rx_thread.start()

    def disconnect(self) -> None:
        """Encerra a thread de recepção e fecha a porta serial."""
        self._stop_rx.set()
        if self._rx_thread is not None:
            self._rx_thread.join(timeout=1.0)
            self._rx_thread = None
        if self._serial is not None and self._serial.is_open:
            self._serial.close()
        self._serial = None

    @property
    def is_connected(self) -> bool:
        return self._serial is not None and self._serial.is_open

    def send(self, payload: bytes) -> None:
        """
        Enquadra e transmite ``payload`` via UART.

        Args:
            payload: Bytes brutos (sem framing).

        Raises:
            CommunicationException: Se a porta não estiver aberta ou a
                escrita falhar.
        """
        if not self.is_connected:
            raise CommunicationException("UARTTransport: porta serial não está aberta")
        frame = encode_frame(payload)
        try:
            self._serial.write(frame)  # type: ignore[union-attr]
        except Exception as exc:
            raise CommunicationException(
                "Falha na escrita na porta UART",
                context={"porta": self._port, "erro": str(exc)},
            ) from exc

    def receive(self, timeout_ms: int = 1000) -> bytes | None:
        """
        Retorna o próximo payload completo decodificado.

        Args:
            timeout_ms: Tempo máximo de espera em ms.

        Returns:
            Payload decodificado, ou None se timeout.
        """
        try:
            return self._rx_queue.get(timeout=timeout_ms / 1000.0)
        except queue.Empty:
            return None

    def _receive_loop(self) -> None:
        """
        Thread de background: lê bytes da serial e alimenta o FrameDecoder.

        Payloads completos são enfileirados em _rx_queue para consumo
        pela thread chamadora de receive(). Frames corrompidos são
        descartados com reset do decoder (resync on error).
        """
        while not self._stop_rx.is_set():
            try:
                if self._serial is None or not self._serial.is_open:
                    break
                chunk = self._serial.read(_CHUNK_SIZE)
                if not chunk:
                    continue
                try:
                    payloads = self._decoder.feed(chunk)
                    for payload in payloads:
                        self._rx_queue.put(payload)
                except FrameCorruptedException:
                    # Fase 2: logger.warning("Frame corrompido descartado")
                    self._decoder.reset()
            except Exception:
                # Protege a thread de crashes por erros de I/O transientes
                break



# ============================================================================
# ORIGEM: communication/i2c/i2c_transport.py
# ============================================================================
"""
Transporte I²C — camada de abstração para sensores e periféricos I²C.

Papel no sistema
-----------------
Diferente do UARTTransport (link principal Pi5 ↔ Pi Zero), o I2CTransport
não implementa o protocolo de mensagens completo (framing + heartbeat).
Ele provê uma interface uniforme (ITransport) para comunicação com sensores
I²C (VL53L0X a 0x29, TCS34725 a 0x29 em bus diferente, HuskyLens a 0x32),
permitindo que os drivers de sensor (Fase 3) sejam escritos contra esta
interface sem depender diretamente do smbus2.

Fundamentos do protocolo I²C
------------------------------
I²C (Inter-Integrated Circuit, Philips 1982) é um protocolo síncrono de
dois fios (SDA + SCL) com arquitetura mestre-escravo. No contexto deste
projeto:
  - Pi Zero 2W é o mestre;
  - VL53L0X, TCS34725 e HuskyLens são escravos com endereços de 7 bits.
  Os registradores dos sensores são acessados por leitura/escrita de blocos
  de bytes no endereço I²C do dispositivo.

Nota sobre ``send()`` / ``receive()`` nesta classe
----------------------------------------------------
Como sensores I²C não têm o conceito de "mensagem delimitada" (ao contrário
do UART), os métodos send()/receive() aqui EXIGEM que ``payload`` carregue
o endereço de registrador no primeiro byte (convenção common nos datasheets
de sensores I²C). A interpretação é:
  send(payload):   payload[0] = registrador; payload[1:] = dados a escrever
  receive(n):      lê n bytes do sensor (retornados como bytes)
A variante read_register() oferece uma API mais legível para os drivers.
"""


try:
    import smbus2 as _smbus2  # type: ignore[import-untyped]
    _SMBUS2_AVAILABLE = True
except ImportError:
    _SMBUS2_AVAILABLE = False


class I2CTransport(ITransport):
    """
    Transporte I²C para um único dispositivo escravo em endereço fixo.

    Uma instância por dispositivo escravo. Exemplo:
        vl53l0x = I2CTransport(bus_number=1, device_address=0x29)
        vl53l0x.connect()
        distance_raw = vl53l0x.read_register(0x14, n_bytes=2)
    """

    __slots__ = ("_bus_number", "_device_address", "_bus")

    def __init__(self, bus_number: int = 1, device_address: int = 0x29) -> None:
        if not _SMBUS2_AVAILABLE:
            raise CommunicationException(
                "smbus2 não instalado. Execute: pip install smbus2",
                context={"bus": bus_number, "address": hex(device_address)},
            )
        self._bus_number = bus_number
        self._device_address = device_address
        self._bus: "_smbus2.SMBus | None" = None

    def connect(self) -> None:
        if self._bus is not None:
            return
        try:
            self._bus = _smbus2.SMBus(self._bus_number)
        except Exception as exc:
            raise CommunicationException(
                f"Falha ao abrir barramento I²C {self._bus_number}",
                context={"erro": str(exc)},
            ) from exc

    def disconnect(self) -> None:
        if self._bus is not None:
            self._bus.close()
            self._bus = None

    @property
    def is_connected(self) -> bool:
        return self._bus is not None

    def send(self, payload: bytes) -> None:
        """
        Escreve ``payload`` no dispositivo.
        payload[0] = endereço do registrador; payload[1:] = dados.
        """
        if not self.is_connected:
            raise CommunicationException("I2CTransport não conectado")
        try:
            self._bus.write_i2c_block_data(  # type: ignore[union-attr]
                self._device_address, payload[0], list(payload[1:])
            )
        except Exception as exc:
            raise CommunicationException(
                "Erro na escrita I²C",
                context={"address": hex(self._device_address), "erro": str(exc)},
            ) from exc

    def receive(self, timeout_ms: int = 1000) -> bytes | None:
        """
        Leitura genérica — retorna None por padrão. Use read_register() nos drivers.
        """
        return None

    def read_register(self, register: int, n_bytes: int = 1) -> bytes:
        """
        Lê ``n_bytes`` a partir do registrador ``register`` do dispositivo.

        Args:
            register: Endereço de registrador (1 byte, 0x00-0xFF).
            n_bytes:  Quantidade de bytes a ler.

        Returns:
            Bytes lidos.
        """
        if not self.is_connected:
            raise CommunicationException("I2CTransport não conectado")
        try:
            data = self._bus.read_i2c_block_data(  # type: ignore[union-attr]
                self._device_address, register, n_bytes
            )
            return bytes(data)
        except Exception as exc:
            raise CommunicationException(
                "Erro na leitura I²C",
                context={
                    "address": hex(self._device_address),
                    "register": hex(register),
                    "n_bytes": n_bytes,
                    "erro": str(exc),
                },
            ) from exc



# ============================================================================
# ORIGEM: communication/spi/spi_transport.py
# ============================================================================
"""
Transporte SPI — ponto de extensão para periféricos SPI.

Papel no sistema
-----------------
SPI (Serial Peripheral Interface, Motorola 1979) é um protocolo síncrono
full-duplex de 4 fios (MOSI, MISO, SCLK, CS) tipicamente mais rápido que
I²C (até dezenas de MHz contra 400 kHz do I²C Fast Mode), porém exige uma
linha CS (Chip Select) dedicada por escravo. No projeto atual, nenhum sensor
da lista (HuskyLens, QTR-8A, VL53L0X, TCS34725) usa SPI — todos são I²C ou
UART. Este módulo é incluído por completude arquitetural e para atender
expansões futuras (ex.: módulo de rádio, display SPI, memória flash externa).

Diferença semântica em relação ao ITransport
---------------------------------------------
SPI é inerentemente full-duplex: cada operação de escrita (MOSI) produz
simultaneamente uma leitura (MISO). Forçar a interface send()/receive()
do ITransport em SPI seria artificialmente restritivo. Por isso,
SPITransport expõe o método transfer() que reflete fielmente a semântica
do protocolo, sem simular a abstração de "mensagem delimitada".
"""


try:
    import spidev as _spidev  # type: ignore[import-untyped]
    _SPIDEV_AVAILABLE = True
except ImportError:
    _SPIDEV_AVAILABLE = False


class SPITransport:
    """
    Abstração de transporte SPI via spidev.

    Uso:
        spi = SPITransport(bus=0, device=0, max_speed_hz=500_000)
        spi.open()
        resposta = spi.transfer([0x01, 0x02, 0x03])
        spi.close()
    """

    __slots__ = ("_bus", "_device", "_max_speed_hz", "_spi")

    def __init__(self, bus: int = 0, device: int = 0, max_speed_hz: int = 500_000) -> None:
        if not _SPIDEV_AVAILABLE:
            raise CommunicationException(
                "spidev não instalado. Execute: pip install spidev",
                context={"bus": bus, "device": device},
            )
        self._bus = bus
        self._device = device
        self._max_speed_hz = max_speed_hz
        self._spi: "_spidev.SpiDev | None" = None

    def open(self) -> None:
        """Abre o dispositivo SPI."""
        if self._spi is not None:
            return
        try:
            spi = _spidev.SpiDev()
            spi.open(self._bus, self._device)
            spi.max_speed_hz = self._max_speed_hz
            self._spi = spi
        except Exception as exc:
            raise CommunicationException(
                f"Falha ao abrir SPI bus={self._bus} device={self._device}",
                context={"erro": str(exc)},
            ) from exc

    def close(self) -> None:
        """Fecha o dispositivo SPI."""
        if self._spi is not None:
            self._spi.close()
            self._spi = None

    @property
    def is_open(self) -> bool:
        return self._spi is not None

    def transfer(self, data: list[int]) -> list[int]:
        """
        Executa uma transferência SPI full-duplex.

        Cada byte em ``data`` é enviado via MOSI e o byte MISO correspondente
        é capturado simultaneamente. O tamanho da resposta é sempre igual ao
        tamanho de ``data``.

        Args:
            data: Lista de bytes a enviar (valores 0-255).

        Returns:
            Lista de bytes recebidos via MISO.
        """
        if not self.is_open:
            raise CommunicationException("SPITransport não está aberto")
        try:
            return self._spi.xfer2(data)  # type: ignore[union-attr]
        except Exception as exc:
            raise CommunicationException(
                "Erro na transferência SPI",
                context={"n_bytes": len(data), "erro": str(exc)},
            ) from exc



# ============================================================================
# ORIGEM: software/logging/log_level.py
# ============================================================================
"""
Enumeração de níveis de severidade do log.

Fundamentação: a hierarquia de níveis segue a convenção RFC 5424 (Syslog),
adaptada para o contexto de robótica:
  DEBUG    → informações detalhadas de depuração, emitidas somente em bancada;
  INFO     → eventos normais do ciclo de vida (mudança de estado, início de módulo);
  WARNING  → anomalia não-crítica, sistema ainda opera nominalmente;
  ERROR    → falha recuperável, ação de contingência foi executada;
  CRITICAL → falha irrecuperável, watchdog deve ser acionado.

Usar IntEnum (em vez de Enum) permite comparações de severidade com operadores
relacionais (<, >=, etc.) sem conversão explícita — essencial para o filtro de
nível mínimo nos loggers.
"""

from enum import IntEnum


class LogLevel(IntEnum):
    DEBUG    = 10
    INFO     = 20
    WARNING  = 30
    ERROR    = 40
    CRITICAL = 50

    @classmethod
    def from_string(cls, name: str) -> "LogLevel":
        """Converte string case-insensitive para LogLevel."""
        try:
            return cls[name.upper()]
        except KeyError:
            valid = ", ".join(m.name for m in cls)
            raise ValueError(f"Nível de log inválido: '{name}'. Válidos: {valid}")



# ============================================================================
# ORIGEM: software/logging/log_entry.py
# ============================================================================
"""
Estrutura imutável de uma entrada de log.

Formato de saída: NDJSON (Newline Delimited JSON / JSON-Lines, conforme
jsonlines.org). Cada entrada ocupa exatamente uma linha no arquivo de log,
tornando-o:
  - processável por ferramentas de linha de comando (grep, jq, awk);
  - carregável de forma incremental pelo log_viewer sem ler o arquivo inteiro;
  - compatível com sistemas de agregação de logs (ELK Stack, Splunk, etc.)
    se o projeto for escalado além da competição.

Dois timestamps são mantidos deliberadamente:
  timestamp_ms: relógio de parede (wall clock, time.time()) → usado para
    correlação com eventos externos e exibição ao operador;
  monotonic_ms: relógio monotônico (time.monotonic()) → usado para medir
    intervalos e detectar regressões de desempenho entre execuções.
"""

import json
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class LogEntry:
    """Registro imutável de um evento de log."""

    timestamp_ms: int                          # wall clock em ms (para exibição)
    monotonic_ms: int                          # monotônico em ms (para deltas)
    level: str                                 # "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"
    module: str                                # ex.: "navigation", "vision.huskylens"
    message: str                               # mensagem legível por humanos
    context: dict[str, Any] = field(default_factory=dict)

    def to_json_line(self) -> str:
        """
        Serializa para uma linha JSON sem quebra de linha no final.

        Chaves abreviadas (ts, mono, lvl, mod, msg, ctx) reduzem o tamanho
        do arquivo em ~35% em relação a nomes completos, importante dado que
        logs de alta frequência (100 Hz) podem gerar megabytes por minuto.
        """
        return json.dumps(
            {
                "ts":   self.timestamp_ms,
                "mono": self.monotonic_ms,
                "lvl":  self.level,
                "mod":  self.module,
                "msg":  self.message,
                "ctx":  self.context,
            },
            ensure_ascii=True,
            separators=(",", ":"),
        )

    @classmethod
    def from_json_line(cls, line: str) -> "LogEntry":
        """Reconstrói um LogEntry a partir de uma linha NDJSON."""
        d = json.loads(line.strip())
        return cls(
            timestamp_ms=d["ts"],
            monotonic_ms=d.get("mono", 0),
            level=d["lvl"],
            module=d["mod"],
            message=d["msg"],
            context=d.get("ctx", {}),
        )



# ============================================================================
# ORIGEM: software/logging/null_logger.py
# ============================================================================
"""
NullLogger — Test Double do tipo Null Object (Woolf, 1997).

O padrão Null Object substitui a verificação explícita de None por um
objeto que implementa a interface completa sem produzir efeitos colaterais.
Aplicado ao logging, permite que qualquer módulo receba um logger por
injeção de dependência sem precisar verificar ``if logger is not None``
antes de cada chamada.

Usos no projeto:
  1. Testes unitários: módulos como PID, vision e navigation recebem
     NullLogger para não poluir a saída dos testes nem criar arquivos;
  2. Pi Zero (camada reativa): o laço de controle a 100 Hz não pode
     tolerar latência de I/O; NullLogger é o logger default dos módulos
     de tempo real, substituído por um AsyncLogger em produção se necessário;
  3. Inicialização: antes do LogManager estar configurado, módulos podem
     operar com NullLogger e migrar para StructuredLogger após CALIBRATION.

Referência: Woolf, B. (1997). "Null Object". Pattern Languages of Program
Design 3, Addison-Wesley.
"""

from typing import Any


class NullLogger:
    """Implementa ILogger sem produzir nenhum efeito colateral."""

    __slots__ = ()

    def debug   (self, message: str, **context: Any) -> None: pass
    def info    (self, message: str, **context: Any) -> None: pass
    def warning (self, message: str, **context: Any) -> None: pass
    def error   (self, message: str, **context: Any) -> None: pass
    def critical(self, message: str, **context: Any) -> None: pass



# ============================================================================
# ORIGEM: software/logging/console_logger.py
# ============================================================================
"""
ConsoleLogger — logger colorizado para desenvolvimento e depuração em bancada.

Usa sequências de escape ANSI (ISO/IEC 6429) para diferenciação visual dos
níveis de severidade. Em ambientes sem suporte a ANSI (ex.: redirecionamento
de stdout para arquivo, terminais Windows sem VT100), as cores são suprimidas
automaticamente via detecção de ``sys.stdout.isatty()``.

Thread-safety: ``print()`` é atômico no nível de chamada em CPython (GIL
garante que uma única chamada não será intercalada), mas saídas de threads
diferentes podem se intercalar na ordem de linhas. Isso é aceitável para
uso em desenvolvimento/depuração; para produção, usar StructuredLogger.

Formato: [NÍVEL   ] <monotônico ms> <módulo>: <mensagem>  {contexto}
Exemplo: [INFO    ] 306311 navigation: seguindo linha  {posicao: 0.02}
"""

import sys
import threading
from typing import Any


_ANSI: dict[str, str] = {
    "DEBUG":    "\033[36m",    # ciano
    "INFO":     "\033[32m",    # verde
    "WARNING":  "\033[33m",    # amarelo
    "ERROR":    "\033[31m",    # vermelho
    "CRITICAL": "\033[1;31m",  # vermelho intenso + negrito
}
_RESET = "\033[0m"


class ConsoleLogger:
    """
    Escreve entradas de log coloridas no stdout (modo síncrono).

    Adequado para desenvolvimento, bancada e execuções de teste interativas.
    NÃO deve ser usado no Pi Zero em produção por conta do custo de I/O.
    """

    __slots__ = ("_module", "_level", "_use_color", "_lock")

    def __init__(
        self,
        module: str,
        level: LogLevel | str = LogLevel.DEBUG,
        use_color: bool | None = None,
    ) -> None:
        self._module = module
        self._level = LogLevel.from_string(level) if isinstance(level, str) else level
        # Auto-detecta suporte a cores pelo terminal
        self._use_color = sys.stdout.isatty() if use_color is None else use_color
        self._lock = threading.Lock()

    def _log(self, level: LogLevel, message: str, context: dict[str, Any]) -> None:
        if level < self._level:
            return
        entry = LogEntry(
            timestamp_ms=wall_clock_timestamp_ms(),
            monotonic_ms=monotonic_timestamp_ms(),
            level=level.name,
            module=self._module,
            message=message,
            context=context,
        )
        color  = _ANSI[level.name] if self._use_color else ""
        reset  = _RESET if self._use_color else ""
        ctx_str = f"  {context}" if context else ""
        line = (
            f"{color}[{level.name:<8}]{reset} "
            f"{entry.monotonic_ms} "
            f"{self._module}: {message}{ctx_str}"
        )
        with self._lock:
            print(line, flush=True)

    def debug   (self, message: str, **ctx: Any) -> None: self._log(LogLevel.DEBUG,    message, ctx)
    def info    (self, message: str, **ctx: Any) -> None: self._log(LogLevel.INFO,     message, ctx)
    def warning (self, message: str, **ctx: Any) -> None: self._log(LogLevel.WARNING,  message, ctx)
    def error   (self, message: str, **ctx: Any) -> None: self._log(LogLevel.ERROR,    message, ctx)
    def critical(self, message: str, **ctx: Any) -> None: self._log(LogLevel.CRITICAL, message, ctx)



# ============================================================================
# ORIGEM: software/logging/structured_logger.py
# ============================================================================
"""
StructuredLogger — implementação de referência de ILogger com saída NDJSON.

Arquitetura de I/O
-------------------
O logger usa escrita SÍNCRONA com buffering de linha (``buffering=1`` no
``open()``), que garante que cada entrada de log seja descarregada para o
sistema operacional imediatamente após a escrita — sem necessidade de
``flush()`` manual. O custo de performance é aceitável no contexto do Pi5
(laço deliberativo a 20 Hz), onde o logging não pertence ao caminho crítico
do controle.

Para o Pi Zero (laço reativo a 100 Hz), o NullLogger é recomendado;
para telemetria de alta frequência, o TelemetryRecorder (Fase 2) é a
ferramenta apropriada.

Rotação de arquivos
--------------------
A rotação é implementada sem dependência de ``logging.handlers``:
  - Verificação de tamanho após cada escrita (stat() → st_size);
  - Rotação: renomeia module.log → module.log.1 → ... → module.log.N;
  - O arquivo mais antigo (module.log.{backup_count}) é descartado.

Esta abordagem permite compreensão e auditoria completas do mecanismo, sem
depender do comportamento específico da biblioteca padrão (que difere entre
CPython e PyPy em alguns cenários de rotação concorrente).

Thread-safety
-------------
Um único ``threading.Lock`` por instância protege o par (write + rotate),
tornando a operação atômica: não é possível que dois threads escrevam
simultaneamente ou que um thread escreva enquanto outro executa a rotação.
"""

import threading
from pathlib import Path
from typing import Any



class StructuredLogger:
    """
    Logger que grava entradas NDJSON em arquivo, com nível mínimo configurável
    e rotação automática por tamanho.

    Ciclo de vida:
        logger = StructuredLogger("navigation", Path("logs/navigation/navigation.log"))
        logger.info("linha detectada", posicao=0.02, timestamp=306311)
        logger.close()   # libera o handle de arquivo

    Como context manager:
        with StructuredLogger(...) as logger:
            logger.info("módulo iniciado")
    """

    __slots__ = (
        "_module",
        "_log_path",
        "_level",
        "_max_size_bytes",
        "_backup_count",
        "_lock",
        "_file",
    )

    def __init__(
        self,
        module: str,
        log_path: Path,
        level: LogLevel | str = LogLevel.INFO,
        max_size_bytes: int = 10 * 1024 * 1024,   # 10 MB
        backup_count: int = 5,
    ) -> None:
        self._module = module
        self._log_path = Path(log_path)
        self._level = LogLevel.from_string(level) if isinstance(level, str) else level
        self._max_size_bytes = max_size_bytes
        self._backup_count = backup_count
        self._lock = threading.Lock()

        # Garante que o diretório existe antes de abrir o arquivo
        self._log_path.parent.mkdir(parents=True, exist_ok=True)
        # buffering=1 → line-buffered (flush automático após \n)
        self._file = self._log_path.open("a", encoding="utf-8", buffering=1)

    # ------------------------------------------------------------------
    # Interface ILogger (software.shared.protocols.logging_protocol)
    # ------------------------------------------------------------------

    def debug   (self, message: str, **ctx: Any) -> None: self._log(LogLevel.DEBUG,    message, ctx)
    def info    (self, message: str, **ctx: Any) -> None: self._log(LogLevel.INFO,     message, ctx)
    def warning (self, message: str, **ctx: Any) -> None: self._log(LogLevel.WARNING,  message, ctx)
    def error   (self, message: str, **ctx: Any) -> None: self._log(LogLevel.ERROR,    message, ctx)
    def critical(self, message: str, **ctx: Any) -> None: self._log(LogLevel.CRITICAL, message, ctx)

    # ------------------------------------------------------------------
    # API adicional
    # ------------------------------------------------------------------

    @property
    def module(self) -> str:
        return self._module

    @property
    def level(self) -> LogLevel:
        return self._level

    def set_level(self, level: LogLevel | str) -> None:
        """Ajusta o nível mínimo em tempo de execução (útil em competição)."""
        with self._lock:
            self._level = LogLevel.from_string(level) if isinstance(level, str) else level

    def close(self) -> None:
        """Fecha o handle de arquivo. Idempotente."""
        with self._lock:
            if self._file and not self._file.closed:
                self._file.flush()
                self._file.close()

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _log(self, level: LogLevel, message: str, context: dict[str, Any]) -> None:
        if level < self._level:
            return
        entry = LogEntry(
            timestamp_ms=wall_clock_timestamp_ms(),
            monotonic_ms=monotonic_timestamp_ms(),
            level=level.name,
            module=self._module,
            message=message,
            context=context,
        )
        line = entry.to_json_line() + "\n"
        with self._lock:
            if self._file.closed:
                return
            self._file.write(line)
            self._rotate_if_needed()

    def _rotate_if_needed(self) -> None:
        """Verifica tamanho e aciona rotação se necessário. Deve ser chamado dentro do lock."""
        try:
            if self._log_path.stat().st_size >= self._max_size_bytes:
                self._rotate()
        except OSError:
            pass  # Falha silenciosa; logging não deve derrubar o sistema

    def _rotate(self) -> None:
        """
        Executa rotação de arquivos dentro do lock.

        Antes: module.log  module.log.1  ...  module.log.{N-1}
        Depois: (novo) module.log  module.log.1  ...  module.log.N
        O arquivo module.log.{backup_count} é descartado.
        """
        self._file.close()

        # Descarta o backup mais antigo
        oldest = Path(f"{self._log_path}.{self._backup_count}")
        if oldest.exists():
            oldest.unlink()

        # Desloca backups existentes: i → i+1 (do mais novo para o mais antigo)
        for i in range(self._backup_count - 1, 0, -1):
            src = Path(f"{self._log_path}.{i}")
            if src.exists():
                src.rename(Path(f"{self._log_path}.{i + 1}"))

        # Rotaciona o log atual → .1
        if self._log_path.exists():
            self._log_path.rename(Path(f"{self._log_path}.1"))

        # Abre novo arquivo corrente
        self._file = self._log_path.open("a", encoding="utf-8", buffering=1)

    # ------------------------------------------------------------------
    # Suporte a context manager
    # ------------------------------------------------------------------

    def __enter__(self) -> "StructuredLogger":
        return self

    def __exit__(self, *_) -> None:
        self.close()

    def __del__(self) -> None:
        self.close()



# ============================================================================
# ORIGEM: software/logging/composite_logger.py
# ============================================================================
"""
CompositeLogger — padrão Composite (GoF) aplicado ao sistema de logging.

Fundamentação: o padrão Composite (Gamma et al., 1994) permite tratar
objetos individuais e composições desses objetos de forma uniforme. Aqui,
um CompositeLogger e um StructuredLogger são ambos tratados como ILogger
pelo código cliente, permitindo:

  1. Fan-out simultâneo: escrever para arquivo E console simultaneamente
     durante desenvolvimento sem alterar o código do módulo que loga;
  2. Log routing hierárquico: o módulo 'navigation' pode ter um
     StructuredLogger (arquivo) + ConsoleLogger (desenvolvimento) +
     TelemetryLogger (futura extensão que publica no barramento);
  3. Testabilidade: substituir o CompositeLogger por um NullLogger em
     testes unitários muda o comportamento sem alterar o código testado.

Isolamento de falhas: uma exceção em um dos loggers filhos é silenciada,
garantindo que a falha de escrita em arquivo (ex.: disco cheio) não impeça
a saída no console — princípio do "melhor esforço" (best-effort) para
instrumentação de observabilidade.

Referência: Gamma, E. et al. (1994). Design Patterns. Addison-Wesley, p. 163.
"""

from typing import Any


class CompositeLogger:
    """
    Encaminha chamadas de log para múltiplos loggers registrados.

    Qualquer objeto que implemente ILogger (incluindo outros
    CompositeLoggers) pode ser adicionado à composição.
    """

    __slots__ = ("_loggers",)

    def __init__(self, *loggers: Any) -> None:
        """
        Args:
            *loggers: Zero ou mais implementações de ILogger a compor.
        """
        self._loggers: list[Any] = list(loggers)

    def add(self, logger: Any) -> "CompositeLogger":
        """Adiciona um logger à composição. Retorna self para encadeamento."""
        self._loggers.append(logger)
        return self

    def remove(self, logger: Any) -> None:
        """Remove um logger da composição. Seguro se não estiver presente."""
        try:
            self._loggers.remove(logger)
        except ValueError:
            pass

    def _fanout(self, method: str, message: str, ctx: dict[str, Any]) -> None:
        for lg in self._loggers:
            try:
                getattr(lg, method)(message, **ctx)
            except Exception:
                pass  # isolamento: falha de um logger não afeta os outros

    def debug   (self, message: str, **ctx: Any) -> None: self._fanout("debug",    message, ctx)
    def info    (self, message: str, **ctx: Any) -> None: self._fanout("info",     message, ctx)
    def warning (self, message: str, **ctx: Any) -> None: self._fanout("warning",  message, ctx)
    def error   (self, message: str, **ctx: Any) -> None: self._fanout("error",    message, ctx)
    def critical(self, message: str, **ctx: Any) -> None: self._fanout("critical", message, ctx)



# ============================================================================
# ORIGEM: software/logging/log_manager.py
# ============================================================================
"""
LogManager — fábrica de loggers orientada a configuração.

Padrão: Abstract Factory + Registry (GoF)
------------------------------------------
O LogManager combina dois padrões:
  - Abstract Factory: cria famílias de loggers (arquivo, console, null) sem
    expor as classes concretas ao código cliente;
  - Registry (também: Service Locator em contexto de IoC): mantém um
    dicionário de instâncias indexadas por módulo, garantindo que cada
    módulo receba sempre a mesma instância (singleton-per-module).

Configuração por ``config/logging.yaml``
-----------------------------------------
A separação entre código e configuração (12-Factor App, fator III)
permite ajustar nível de log e destinos em competição sem recompilar
ou alterar o código — requisito prático crítico: durante o debug de
campo, o operador muda ``log_level: DEBUG`` no YAML, reinicia, e
obtém rastreabilidade completa sem modificar nenhum .py.

Módulos não listados em ``modules:`` recebem um logger no subdiretório
padrão ``{log_dir}/{module}/{module}.log``, garantindo que novos módulos
adicionados nas fases seguintes funcionem imediatamente sem editar o YAML.

Ciclo de vida recomendado
--------------------------
    manager = LogManager.from_config(Path("config/logging.yaml"))
    nav_logger = manager.get_logger("navigation")
    pid_logger = manager.get_logger("pid")
    ...
    manager.close_all()   # no shutdown ordenado
"""

import threading
from pathlib import Path
from typing import Any

import yaml



class LogManager:
    """
    Fábrica e registro de loggers configurados por YAML.

    Thread-safe: o dicionário interno é protegido por RLock para suportar
    criação concorrente de loggers por múltiplos módulos na inicialização.
    """

    def __init__(self, config: dict[str, Any]) -> None:
        self._config = config
        self._default_level = LogLevel.from_string(config.get("log_level", "INFO"))
        self._log_dir = Path(config.get("log_dir", "logs/"))

        rot = config.get("rotation", {})
        self._max_bytes = int(rot.get("max_size_mb", 10)) * 1024 * 1024
        self._backup_count = int(rot.get("backup_count", 5))

        # Mapeamento módulo → diretório personalizado (do YAML)
        self._module_dirs: dict[str, str] = config.get("modules", {})

        self._loggers: dict[str, Any] = {}
        self._lock = threading.RLock()

    # ------------------------------------------------------------------
    # Factory methods
    # ------------------------------------------------------------------

    @classmethod
    def from_config(cls, config_path: Path) -> "LogManager":
        """
        Cria um LogManager a partir de um arquivo YAML.

        Args:
            config_path: Caminho para ``config/logging.yaml``.

        Returns:
            LogManager configurado e pronto para uso.
        """
        with config_path.open(encoding="utf-8") as fh:
            config = yaml.safe_load(fh)
        return cls(config)

    @classmethod
    def with_defaults(cls, log_dir: str = "logs/", level: str = "INFO") -> "LogManager":
        """Cria um LogManager com configuração mínima (sem YAML) — útil em testes."""
        return cls({"log_level": level, "log_dir": log_dir, "modules": {}})

    # ------------------------------------------------------------------
    # API principal
    # ------------------------------------------------------------------

    def get_logger(self, module: str) -> StructuredLogger:
        """
        Retorna (ou cria) o StructuredLogger dedicado a ``module``.

        O primeiro acesso cria o logger e o arquivo de log; acessos
        subsequentes retornam a instância cacheada (singleton-per-module).
        """
        with self._lock:
            if module not in self._loggers:
                self._loggers[module] = self._create_structured(module)
            return self._loggers[module]

    def get_console_logger(self, module: str, level: LogLevel | None = None) -> ConsoleLogger:
        """Retorna um ConsoleLogger para uso em desenvolvimento/bancada."""
        return ConsoleLogger(module=module, level=level or self._default_level)

    def get_null_logger(self) -> NullLogger:
        """Retorna um NullLogger compartilhado (stateless, sempre seguro)."""
        return NullLogger()

    def get_composite_logger(self, module: str) -> CompositeLogger:
        """
        Retorna um CompositeLogger combinando arquivo + console.

        Útil durante desenvolvimento quando se quer tanto persistência
        em arquivo quanto visibilidade imediata no terminal.
        """
        return CompositeLogger(
            self.get_logger(module),
            self.get_console_logger(module),
        )

    def set_global_level(self, level: LogLevel | str) -> None:
        """Ajusta o nível de todos os loggers em cache — para debug em campo."""
        lvl = LogLevel.from_string(level) if isinstance(level, str) else level
        with self._lock:
            for logger in self._loggers.values():
                if hasattr(logger, "set_level"):
                    logger.set_level(lvl)

    def close_all(self) -> None:
        """Fecha todos os handles de arquivo. Deve ser chamado no shutdown."""
        with self._lock:
            for logger in self._loggers.values():
                if hasattr(logger, "close"):
                    try:
                        logger.close()
                    except Exception:
                        pass
            self._loggers.clear()

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _log_path_for(self, module: str) -> Path:
        """Determina o caminho do arquivo de log para um módulo."""
        if module in self._module_dirs:
            base = Path(self._module_dirs[module])
        else:
            base = self._log_dir / module
        return base / f"{module}.log"

    def _create_structured(self, module: str) -> StructuredLogger:
        return StructuredLogger(
            module=module,
            log_path=self._log_path_for(module),
            level=self._default_level,
            max_size_bytes=self._max_bytes,
            backup_count=self._backup_count,
        )



# ============================================================================
# ORIGEM: software/telemetry/telemetry_record.py
# ============================================================================
"""
TelemetryRecord — unidade atômica de dado de telemetria.

Distinção fundamental entre Log e Telemetria
---------------------------------------------
  Log:       dado textual, qualitativo, orientado a evento discreto;
             ex.: "linha perdida em t=5432 ms"
  Telemetria: série temporal numérica, quantitativa, amostrada a taxa
             constante; ex.: posição_erro=0.02 @ 100 Hz

Esta distinção justifica a existência de dois subsistemas separados:
  - software.logging produz dados para diagnóstico e depuração;
  - software.telemetry produz dados para análise de desempenho, tuning
    de PID e otimização pós-competição via tools/telemetry_viewer.

Convenção de unidades
----------------------
O campo ``unit`` segue o sistema SI (mm, mm/s, rad, rad/s, %, V, A, Hz),
com exceção de ângulos de servo (deg, por alinhamento com a API de hardware)
e percentuais de duty cycle (%). A uniformidade de unidades é essencial
para que os gráficos do telemetry_viewer não exijam configuração manual
de escala por série.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TelemetryRecord:
    """Amostra única de uma métrica de telemetria."""

    timestamp_ms: int    # relógio monotônico em ms — base para eixo X do gráfico
    module: str          # ex.: "pid", "vision", "navigation"
    metric: str          # ex.: "line_position_error", "motor_left_speed"
    value: float         # valor numérico (int convertido a float para uniformidade)
    unit: str = ""       # "mm", "mm/s", "deg", "%", "V", "" para adimensional

    def to_dict(self) -> dict:
        """Serialização para exportação NDJSON no TelemetryExporter."""
        return {
            "ts":     self.timestamp_ms,
            "mod":    self.module,
            "metric": self.metric,
            "val":    self.value,
            "unit":   self.unit,
        }



# ============================================================================
# ORIGEM: software/telemetry/telemetry_buffer.py
# ============================================================================
"""
TelemetryBuffer — buffer circular thread-safe para séries temporais.

Escolha de implementação: collections.deque com maxlen
--------------------------------------------------------
``collections.deque(maxlen=N)`` provê:
  - O(1) amortizado para append() e pop() em ambas as extremidades;
  - Evicção automática do elemento mais antigo quando a capacidade é
    atingida (semântica de buffer circular FIFO — Ring Buffer, conforme
    Knuth, TAOCP Vol. 1, §2.2.2);
  - Menos overhead de alocação que list + slice periódico.

A escolha de N=1000 no default acomoda 10 segundos de telemetria a 100 Hz,
suficiente para análise de comportamento em uma tentativa completa de
transposição de obstáculo ou rampa, sem consumo excessivo de memória RAM
(~180 KB para TelemetryRecord com valores float64).

Thread-safety
-------------
Embora ``deque`` seja thread-safe para operações individuais em CPython
(GIL protege append/pop), as operações compostas (verificar tamanho + ler
slice) NÃO são atômicas. O Lock explícito garante corretude em todas as
implementações de Python e em operações compostas.
"""

import threading
from collections import deque



class TelemetryBuffer:
    """
    Buffer circular thread-safe para armazenamento de TelemetryRecords.

    Tamanho máximo (capacidade) é fixo na construção; registros mais
    antigos são descartados automaticamente quando a capacidade é atingida.
    """

    __slots__ = ("_buffer", "_lock", "_capacity")

    def __init__(self, capacity: int = 1000) -> None:
        self._capacity = capacity
        self._buffer: deque[TelemetryRecord] = deque(maxlen=capacity)
        self._lock = threading.Lock()

    def append(self, record: TelemetryRecord) -> None:
        """Adiciona um registro. Descarta o mais antigo se a capacidade for atingida."""
        with self._lock:
            self._buffer.append(record)

    def get_recent(self, n: int) -> list[TelemetryRecord]:
        """Retorna os ``n`` registros mais recentes (ou todos se n > tamanho)."""
        with self._lock:
            if n >= len(self._buffer):
                return list(self._buffer)
            return list(self._buffer)[-n:]

    def get_all(self) -> list[TelemetryRecord]:
        """Retorna cópia de todos os registros do buffer."""
        with self._lock:
            return list(self._buffer)

    def filter(self, module: str | None = None, metric: str | None = None) -> list[TelemetryRecord]:
        """Filtra registros por módulo e/ou métrica."""
        with self._lock:
            records = list(self._buffer)
        if module:
            records = [r for r in records if r.module == module]
        if metric:
            records = [r for r in records if r.metric == metric]
        return records

    def clear(self) -> None:
        """Esvazia o buffer."""
        with self._lock:
            self._buffer.clear()

    @property
    def size(self) -> int:
        """Número de registros atualmente no buffer."""
        with self._lock:
            return len(self._buffer)

    @property
    def capacity(self) -> int:
        """Capacidade máxima do buffer."""
        return self._capacity

    @property
    def is_full(self) -> bool:
        with self._lock:
            return len(self._buffer) == self._capacity



# ============================================================================
# ORIGEM: software/telemetry/telemetry_recorder.py
# ============================================================================
"""
TelemetryRecorder — ponto de entrada único para registro de métricas.

Papel arquitetural
-------------------
O TelemetryRecorder centraliza o registro de séries temporais, servindo
dois propósitos simultâneos:

  1. Armazenamento em buffer circular (TelemetryBuffer): permite que
     módulos de análise (pid_tuner, telemetry_viewer) consultem os N
     registros mais recentes sem I/O de arquivo;
  2. Publicação no barramento (Topics.TELEMETRY): permite que qualquer
     módulo subscrito ao tópico reaja em tempo real — ex.: o exporter
     persiste em arquivo; um futuro módulo de alertas poderia disparar
     um evento ao detectar motor_speed fora da faixa esperada.

Esta dualidade (buffer + pub/sub) segue o padrão Observer combinado com
o padrão Repository: o TelemetryRecorder age como repositório local de
métricas E como sujeito observável.

API de uso típico
------------------
    recorder.record("pid",       "line_position_error", error,    unit="mm")
    recorder.record("motors",    "left_speed",          speed_l,  unit="mm/s")
    recorder.record("motors",    "right_speed",         speed_r,  unit="mm/s")
    recorder.record("vl53l0x",   "distance",            dist_mm,  unit="mm")
    recorder.record("tcs34725",  "red_channel",         r_val)

Frequência de registro
-----------------------
O recorder é O(1) por chamada (append ao deque + publish ao bus).
A 100 Hz e com 5 métricas por ciclo, o throughput é 500 registros/s —
confortavelmente dentro das capacidades do Pi Zero 2W sem impactar o PID.
"""

from typing import Any, TYPE_CHECKING


class TelemetryRecorder:
    """
    Registra TelemetryRecords no buffer e publica no barramento.

    Stateful mas thread-safe: pode ser chamado de múltiplas threads
    (ex.: thread do PID controller e thread do vision module).
    """

    __slots__ = ("_bus", "_logger", "_buffer")

    def __init__(
        self,
        bus: "IMessageBus",
        logger: "ILogger",
        buffer_capacity: int = 1000,
    ) -> None:
        self._bus = bus
        self._logger = logger
        self._buffer = TelemetryBuffer(buffer_capacity)

    # ------------------------------------------------------------------
    # API de registro
    # ------------------------------------------------------------------

    def record(
        self,
        module: str,
        metric: str,
        value: float | int,
        unit: str = "",
    ) -> None:
        """
        Registra uma amostra de métrica.

        Args:
            module: Nome do módulo fonte (ex.: "pid", "navigation").
            metric: Nome da métrica (ex.: "line_error", "left_motor_speed").
            value:  Valor numérico da amostra.
            unit:   Unidade SI ou convenção do projeto (ex.: "mm", "%", "deg").
        """
        rec = TelemetryRecord(
            timestamp_ms=monotonic_timestamp_ms(),
            module=module,
            metric=metric,
            value=float(value),
            unit=unit,
        )
        self._buffer.append(rec)
        self._bus.publish(Topics.TELEMETRY, rec)

    def record_many(self, module: str, readings: dict[str, tuple[float, str]]) -> None:
        """
        Registra múltiplas métricas do mesmo módulo em um único instante.

        Args:
            module:   Módulo fonte.
            readings: {metric_name: (value, unit)} — ex.:
                      {"left_speed": (300.0, "mm/s"), "right_speed": (298.5, "mm/s")}
        """
        for metric, (value, unit) in readings.items():
            self.record(module, metric, value, unit)

    # ------------------------------------------------------------------
    # API de consulta
    # ------------------------------------------------------------------

    def get_recent(self, n: int = 100) -> list[TelemetryRecord]:
        """Retorna os ``n`` registros mais recentes do buffer."""
        return self._buffer.get_recent(n)

    def get_by_metric(
        self,
        module: str,
        metric: str,
        n: int = 100,
    ) -> list[TelemetryRecord]:
        """Filtra registros por módulo e nome de métrica."""
        return self._buffer.filter(module=module, metric=metric)[-n:]

    def get_latest_value(self, module: str, metric: str) -> float | None:
        """Retorna o valor mais recente de uma métrica, ou None se não disponível."""
        records = self._buffer.filter(module=module, metric=metric)
        return records[-1].value if records else None

    @property
    def buffer_size(self) -> int:
        """Quantidade atual de registros no buffer."""
        return self._buffer.size

    def clear(self) -> None:
        """Esvazia o buffer (útil entre tentativas/execuções)."""
        self._buffer.clear()
        self._logger.info("Buffer de telemetria limpo", modulo="telemetry")



# ============================================================================
# ORIGEM: software/telemetry/telemetry_exporter.py
# ============================================================================
"""
TelemetryExporter — persistência de telemetria em arquivo NDJSON.

Dois modos de exportação
-------------------------
  1. Contínuo (streaming): subscribes to Topics.TELEMETRY and writes
     each record as it arrives — adequado para gravação em tempo real
     durante a execução da missão;
  2. Snapshot (one-shot): exporta os N registros mais recentes do buffer
     do TelemetryRecorder — adequado para análise pós-execução ou para
     salvar o estado antes de um reset.

Escolha de NDJSON para telemetria
-----------------------------------
O mesmo formato NDJSON do log permite que o tools/telemetry_viewer processe
o arquivo com a mesma infraestrutura do log_viewer:
  cat data/telemetry/session_001.jsonl | jq 'select(.mod=="pid")'
  cat data/telemetry/session_001.jsonl | jq '.val' | gnuplot -e "plot '-' with lines"

Flush explícito por linha garante que registros não fiquem perdidos em
buffer de I/O em caso de crash (importante para análise pós-falha).
"""

import json
import threading
from pathlib import Path
from typing import Any, TYPE_CHECKING


class TelemetryExporter:
    """
    Persiste TelemetryRecords em arquivo NDJSON.

    Uso no modo contínuo:
        exporter = TelemetryExporter(Path("data/telemetry/run_001.jsonl"), recorder, logger)
        exporter.start(bus)       # subscreve ao barramento
        # ... missão em execução ...
        exporter.stop(bus)        # fecha arquivo

    Uso no modo snapshot:
        exporter.export_snapshot(n=500)
    """

    __slots__ = ("_path", "_recorder", "_logger", "_file", "_lock", "_running")

    def __init__(
        self,
        export_path: Path,
        recorder: "TelemetryRecorder",
        logger: "ILogger",
    ) -> None:
        self._path = Path(export_path)
        self._recorder = recorder
        self._logger = logger
        self._file = None
        self._lock = threading.Lock()
        self._running = False

    def start(self, bus: "IMessageBus") -> None:
        """Inicia exportação contínua subscrevendo ao barramento de telemetria."""
        if self._running:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._file = self._path.open("a", encoding="utf-8", buffering=1)
        bus.subscribe(Topics.TELEMETRY, self._on_record)
        self._running = True
        self._logger.info("Exportação contínua de telemetria iniciada", path=str(self._path))

    def stop(self, bus: "IMessageBus") -> None:
        """Para a exportação contínua e fecha o arquivo."""
        if not self._running:
            return
        bus.unsubscribe(Topics.TELEMETRY, self._on_record)
        self._running = False
        with self._lock:
            if self._file and not self._file.closed:
                self._file.flush()
                self._file.close()
                self._file = None
        self._logger.info("Exportação de telemetria encerrada", path=str(self._path))

    def export_snapshot(self, n: int = 100) -> int:
        """
        Exporta os ``n`` registros mais recentes do buffer em modo one-shot.

        Returns:
            Número de registros exportados.
        """
        records = self._recorder.get_recent(n)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("w", encoding="utf-8") as fh:
            for rec in records:
                fh.write(json.dumps(rec.to_dict(), separators=(",", ":")) + "\n")
        self._logger.info(
            "Snapshot de telemetria exportado",
            path=str(self._path),
            registros=len(records),
        )
        return len(records)

    def _on_record(self, record: TelemetryRecord) -> None:
        """Callback do barramento — escreve um registro no arquivo."""
        line = json.dumps(record.to_dict(), separators=(",", ":")) + "\n"
        with self._lock:
            if self._file and not self._file.closed:
                self._file.write(line)



# ============================================================================
# ORIGEM: software/diagnostics/health_check.py
# ============================================================================
"""
Contratos e tipos de dados para verificações de saúde do sistema.

Padrão: Strategy + Template Method
------------------------------------
IHealthCheck define o contrato de uma verificação (Strategy): qualquer
objeto que implemente ``run() → HealthCheckResult`` pode ser registrado
no SelfTest, independente do que verifica ou como. Isso permite adicionar
verificações de hardware (Fase 3: sensores, motores) sem alterar o
orquestrador SelfTest.

O campo ``elapsed_ms`` em HealthCheckResult é intencional: verificações
que excedam um limiar de tempo (ex.: VL53L0X não respondendo em 100 ms)
indicam lentidão que pode degradar o laço de controle, não apenas falha
binária. Isso distingue "hardware com defeito" de "hardware lento".

Resultado tripartido vs. booleano
-----------------------------------
``passed: bool`` foi preferido a um enum PASS/WARN/FAIL por simplicidade:
  - O SelfTest usa ``all_passed`` para decidir se avança para CALIBRATION;
  - Verificações que deveriam gerar WARNING podem ser modeladas como
    HealthCheckResult(passed=True, message="WARN: ...") se não forem
    bloqueantes;
  - Na Fase 5 (state_machine), a transição SELF_TEST → CALIBRATION pode
    ser parametrizada com o limiar de falhas toleradas.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class HealthCheckResult:
    """Resultado de uma única verificação de saúde do sistema."""

    name: str                              # identificador da verificação
    passed: bool                           # True = aprovada
    message: str                           # descrição legível do resultado
    elapsed_ms: int                        # tempo decorrido na execução
    context: dict[str, Any] = field(default_factory=dict)

    def __str__(self) -> str:
        status = "PASS" if self.passed else "FAIL"
        return f"[{status}] {self.name} ({self.elapsed_ms} ms): {self.message}"


class IHealthCheck(ABC):
    """
    Contrato para verificações de saúde executadas durante o SELF_TEST.

    Cada verificação é atômica, idempotente e livre de efeitos colaterais
    duradouros — deve ser segura de executar múltiplas vezes sem alterar
    o estado do sistema.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Nome único da verificação (ex.: 'message_bus', 'logger_filesystem')."""

    @abstractmethod
    def run(self) -> HealthCheckResult:
        """
        Executa a verificação e retorna o resultado.

        Não deve levantar exceções: exceções internas devem ser capturadas
        e retornadas como HealthCheckResult(passed=False, message=str(exc)).
        """



# ============================================================================
# ORIGEM: software/diagnostics/self_test_report.py
# ============================================================================
"""
SelfTestReport — agregador imutável dos resultados de self-test.

Fundamentação: Relatório como Value Object (Evans, 2003 — DDD)
---------------------------------------------------------------
SelfTestReport é um Value Object: sua identidade é definida pelos
seus atributos (lista de resultados + timestamp), não por uma chave
de banco de dados ou referência de memória. Isso o torna:
  - Seguro para comparação por valor em testes (``assert report_a == report_b``);
  - Serializável de forma trivial (nenhum estado interno não-reproduzível);
  - Imutável após construção — uma vez que o self-test terminou, o relatório
    não pode ser retroativamente alterado, o que mantém a rastreabilidade
    auditável exigida para análise pós-competição.

Estrutura de decisão em BOOT
------------------------------
A propriedade ``all_passed`` é o predicado que a máquina de estados (Fase 5)
usará na transição SELF_TEST → CALIBRATION:
  - all_passed == True  → transição normal
  - all_passed == False → transição para EMERGENCY_STOP ou re-tentativa,
    dependendo da política configurada no robot.yaml

O campo ``failed_checks`` provê granularidade: distinção entre
"sensor VL53L0X ausente" (crítico) e "diretório de log não criado"
(não-crítico para operação) é responsabilidade das políticas da Fase 5,
não do relatório em si.

Referência: Evans, E. (2003). Domain-Driven Design. Addison-Wesley, cap. 5.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING


@dataclass(slots=True)
class SelfTestReport:
    """Relatório agregado dos resultados de todas as verificações de self-test."""

    results: list["HealthCheckResult"]
    timestamp_ms: int = field(default_factory=monotonic_timestamp_ms)
    wall_timestamp_ms: int = field(default_factory=wall_clock_timestamp_ms)

    # ------------------------------------------------------------------
    # Propriedades de agregação
    # ------------------------------------------------------------------

    @property
    def all_passed(self) -> bool:
        """True somente se TODAS as verificações foram aprovadas."""
        return all(r.passed for r in self.results)

    @property
    def pass_count(self) -> int:
        return sum(1 for r in self.results if r.passed)

    @property
    def fail_count(self) -> int:
        return sum(1 for r in self.results if not r.passed)

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def failed_checks(self) -> list["HealthCheckResult"]:
        """Lista das verificações reprovadas, em ordem de execução."""
        return [r for r in self.results if not r.passed]

    @property
    def total_elapsed_ms(self) -> int:
        """Soma do tempo de execução de todas as verificações."""
        return sum(r.elapsed_ms for r in self.results)

    # ------------------------------------------------------------------
    # Serialização
    # ------------------------------------------------------------------

    def to_dict(self) -> dict:
        """Serialização completa para persistência JSON."""
        return {
            "timestamp_ms":       self.timestamp_ms,
            "wall_timestamp_ms":  self.wall_timestamp_ms,
            "all_passed":         self.all_passed,
            "pass_count":         self.pass_count,
            "fail_count":         self.fail_count,
            "total":              self.total,
            "total_elapsed_ms":   self.total_elapsed_ms,
            "results": [
                {
                    "name":       r.name,
                    "passed":     r.passed,
                    "message":    r.message,
                    "elapsed_ms": r.elapsed_ms,
                    "context":    r.context,
                }
                for r in self.results
            ],
        }

    def to_text_summary(self) -> str:
        """Resumo legível por humanos — exibido no display ou no log de BOOT."""
        lines = [
            "═" * 55,
            f"  SELF-TEST  {self.pass_count}/{self.total} aprovadas  "
            f"{'✓ OK' if self.all_passed else '✗ FALHA'}",
            "─" * 55,
        ]
        for r in self.results:
            mark = "  ✓" if r.passed else "  ✗"
            lines.append(f"{mark}  {r.name:<35} {r.elapsed_ms:>4} ms")
            if not r.passed:
                lines.append(f"     └─ {r.message}")
        lines += [
            "─" * 55,
            f"  Tempo total: {self.total_elapsed_ms} ms",
            "═" * 55,
        ]
        return "\n".join(lines)



# ============================================================================
# ORIGEM: software/diagnostics/self_test.py
# ============================================================================
"""
SelfTest — orquestrador de verificações de saúde do sistema.

Posição no fluxo de BOOT
--------------------------
Conforme o documento "Máquina de Estados" do projeto:

  BOOT → INITIALIZATION → SELF_TEST → CALIBRATION → WAIT_START_BUTTON

O SelfTest é executado exclusivamente na fase SELF_TEST. Ele recebe um
conjunto de IHealthCheck registrados durante INITIALIZATION e os executa
sequencialmente, produzindo um SelfTestReport. A máquina de estados (Fase 5)
decide, com base em ``report.all_passed``, se avança ou entra em EMERGENCY_STOP.

Sequencialidade intencional
-----------------------------
As verificações são executadas SEQUENCIALMENTE (não em paralelo) por três
razões:
  1. Dependência implícita de ordem: verificar o barramento de mensagens
     (MessageBusHealthCheck) antes de verificar a comunicação UART faz
     sentido — se o bus falha, a verificação UART perderia informação de
     causa raiz;
  2. Determinismo de temporização: execuções paralelas com timeout
     compartilhado criam condições de corrida difíceis de depurar em campo;
  3. Recursos limitados: Pi Zero 2W (512 MB RAM, 4 cores A53) — threads
     adicionais durante boot reduzem a previsibilidade do scheduler.

Timeout por verificação
------------------------
Cada verificação tem um timeout individual (``check_timeout_ms``). Se o
método ``run()`` não retornar dentro do prazo, o SelfTest registra o
resultado como FAIL com mensagem "timeout". Isso é implementado via
``concurrent.futures.ThreadPoolExecutor`` com ``future.result(timeout)``,
que isola a execução em thread dedicada e cancela via timeout sem bloquear
a thread principal.

Publicação de progresso no barramento
---------------------------------------
Cada resultado é publicado em Topics.DIAGNOSTICS imediatamente após a
execução da respectiva verificação — o display (conforme README do projeto)
pode exibir o progresso em tempo real durante o boot, sem aguardar o
relatório final completo.
"""

import concurrent.futures
from typing import TYPE_CHECKING


class SelfTest:
    """
    Orquestrador sequencial de IHealthCheck com timeout e publicação de progresso.

    Uso:
        self_test = SelfTest(bus, logger)
        self_test.register(MessageBusHealthCheck(bus))
        self_test.register(FilesystemHealthCheck(log_dir=Path("logs/")))
        report = self_test.run_all()
        if not report.all_passed:
            # Acionar EMERGENCY_STOP ou re-tentativa (decisão da FSM, Fase 5)
            pass
    """

    __slots__ = ("_bus", "_logger", "_checks")

    def __init__(self, bus: "IMessageBus", logger: "ILogger") -> None:
        self._bus = bus
        self._logger = logger
        self._checks: list[IHealthCheck] = []

    def register(self, check: IHealthCheck) -> "SelfTest":
        """
        Registra uma verificação de saúde. Retorna self para encadeamento.

        A ordem de registro define a ordem de execução — registrar verificações
        de dependências antes das que delas dependem.
        """
        self._checks.append(check)
        return self

    def register_many(self, *checks: IHealthCheck) -> "SelfTest":
        """Registra múltiplas verificações em uma única chamada."""
        for check in checks:
            self.register(check)
        return self

    def run_all(self, check_timeout_ms: int = 2000) -> SelfTestReport:
        """
        Executa todas as verificações registradas sequencialmente.

        Args:
            check_timeout_ms: Tempo máximo por verificação individual em ms.
                              Verificações que excederem o prazo são registradas
                              como FAIL com mensagem de timeout.

        Returns:
            SelfTestReport com resultados de todas as verificações.
        """
        self._logger.info(
            "Iniciando self-test",
            total_verificacoes=len(self._checks),
            timeout_por_verificacao_ms=check_timeout_ms,
        )
        results: list[HealthCheckResult] = []

        for check in self._checks:
            result = self._run_with_timeout(check, check_timeout_ms)
            results.append(result)

            # Publica resultado imediato no barramento → display/telemetry pode reagir
            self._bus.publish(Topics.DIAGNOSTICS, result)

            if result.passed:
                self._logger.info(f"✓ {check.name}", elapsed_ms=result.elapsed_ms)
            else:
                self._logger.error(
                    f"✗ {check.name}",
                    mensagem=result.message,
                    elapsed_ms=result.elapsed_ms,
                )

        report = SelfTestReport(results=results)
        self._logger.info(
            "Self-test concluído",
            aprovadas=report.pass_count,
            reprovadas=report.fail_count,
            total=report.total,
            all_passed=report.all_passed,
        )
        return report

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _run_with_timeout(
        self,
        check: IHealthCheck,
        timeout_ms: int,
    ) -> HealthCheckResult:
        """
        Executa ``check.run()`` em thread isolada com timeout.

        O uso de ThreadPoolExecutor (max_workers=1) garante que:
          - A thread principal nunca bloqueia indefinidamente;
          - O timeout é aplicado com precisão de ±10 ms (granularidade do
            scheduler do Linux em modo não-RT).
        """
        timeout_s = timeout_ms / 1000.0
        start_ms = monotonic_timestamp_ms()

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(check.run)
            try:
                return future.result(timeout=timeout_s)
            except concurrent.futures.TimeoutError:
                elapsed = monotonic_timestamp_ms() - start_ms
                return HealthCheckResult(
                    name=check.name,
                    passed=False,
                    message=f"Timeout: verificação não retornou em {timeout_ms} ms",
                    elapsed_ms=elapsed,
                )
            except Exception as exc:
                elapsed = monotonic_timestamp_ms() - start_ms
                return HealthCheckResult(
                    name=check.name,
                    passed=False,
                    message=f"Exceção não tratada: {type(exc).__name__}: {exc}",
                    elapsed_ms=elapsed,
                )



# ============================================================================
# ORIGEM: software/diagnostics/builtin_checks.py
# ============================================================================
"""
Verificações de saúde embutidas executadas durante o SELF_TEST.

Taxonomia de verificações por camada (Fase 2)
----------------------------------------------
As verificações são organizadas em ordem crescente de dependência —
uma verificação de nível N só faz sentido se as de nível N-1 passaram:

  Nível 1 — Infraestrutura de software (sem hardware):
    MessageBusHealthCheck   → o barramento Pub/Sub funciona?
    LoggerHealthCheck       → o logger consegue escrever?
    FilesystemHealthCheck   → os diretórios de log são criáveis e graváveis?

  Nível 2 — Comunicação (hardware virtual / loopback):
    CommunicationLoopbackHealthCheck → o pipeline frame/deframe é funcional?

  Nível 3 — Temporização:
    TimingHealthCheck → o relógio monotônico tem resolução suficiente?

Fases futuras acrescentarão:
  Nível 4 — Hardware (Fase 3):
    HuskyLensHealthCheck, QTR8AHealthCheck, VL53L0XHealthCheck, TCS34725HealthCheck
  Nível 5 — Comunicação real (Fase 3):
    UARTLoopbackHealthCheck → eco real no Pi Zero

A separação de verificações em níveis permite que a máquina de estados
(Fase 5) execute apenas o subconjunto necessário dependendo do contexto
(ex.: re-boot após queda de comunicação: pular verificações de nível 3+).
"""

import time
from pathlib import Path
from typing import Any, TYPE_CHECKING


# ---------------------------------------------------------------------------
# Nível 1 — Infraestrutura de software
# ---------------------------------------------------------------------------

class MessageBusHealthCheck(IHealthCheck):
    """
    Verifica se o InMemoryMessageBus consegue publicar e entregar um evento.

    Implementa um padrão de eco (self-subscribe → publish → verify receipt):
    a verificação se subscreve em um tópico de teste, publica um evento e
    confirma que o callback foi invocado — garantindo que todo o pipeline
    Pub/Sub (subscribe, publish, callback) está funcional.
    """

    def __init__(self, bus: "IMessageBus") -> None:
        self._bus = bus

    @property
    def name(self) -> str:
        return "message_bus.publish_subscribe"

    def run(self) -> HealthCheckResult:
        start = monotonic_timestamp_ms()
        received: list[Any] = []
        test_topic = "_health_check_test_"
        sentinel = object()

        def handler(event: Any) -> None:
            received.append(event)

        try:
            self._bus.subscribe(test_topic, handler)
            self._bus.publish(test_topic, sentinel)
            self._bus.unsubscribe(test_topic, handler)

            elapsed = monotonic_timestamp_ms() - start
            if received and received[0] is sentinel:
                return HealthCheckResult(
                    name=self.name, passed=True,
                    message="Publish/Subscribe funcional",
                    elapsed_ms=elapsed,
                )
            return HealthCheckResult(
                name=self.name, passed=False,
                message="Evento publicado não foi entregue ao callback",
                elapsed_ms=elapsed,
            )
        except Exception as exc:
            return HealthCheckResult(
                name=self.name, passed=False,
                message=f"Exceção: {exc}",
                elapsed_ms=monotonic_timestamp_ms() - start,
            )


class LoggerHealthCheck(IHealthCheck):
    """
    Verifica se o logger consegue executar todos os níveis sem exceção.

    Esta verificação NÃO verifica se a escrita em arquivo ocorreu
    (isso é responsabilidade de FilesystemHealthCheck); verifica apenas
    que a API do logger é funcional — útil para detectar configurações
    incorretas de nível ou callbacks com bugs.
    """

    def __init__(self, logger: "ILogger", module_name: str = "diagnostics") -> None:
        self._logger = logger
        self._module = module_name

    @property
    def name(self) -> str:
        return f"logger.{self._module}.api"

    def run(self) -> HealthCheckResult:
        start = monotonic_timestamp_ms()
        try:
            self._logger.debug   ("health_check: debug",    check=self.name)
            self._logger.info    ("health_check: info",     check=self.name)
            self._logger.warning ("health_check: warning",  check=self.name)
            self._logger.error   ("health_check: error",    check=self.name)
            self._logger.critical("health_check: critical", check=self.name)
            return HealthCheckResult(
                name=self.name, passed=True,
                message="Todos os níveis de log executados sem exceção",
                elapsed_ms=monotonic_timestamp_ms() - start,
            )
        except Exception as exc:
            return HealthCheckResult(
                name=self.name, passed=False,
                message=f"Exceção na API de log: {exc}",
                elapsed_ms=monotonic_timestamp_ms() - start,
            )


class FilesystemHealthCheck(IHealthCheck):
    """
    Verifica se o diretório de logs é criável, gravável e legível.

    Escreve um arquivo temporário (_health_check.tmp), lê de volta o
    conteúdo e remove o arquivo — confirma que o sistema de arquivos
    está montado com as permissões corretas. Crítico nos Pis porque:
      - SD cards podem ser montados como read-only após corrupção;
      - O diretório de logs pode não ter sido criado na primeira execução.
    """

    _SENTINEL = b"OBR_HEALTH_CHECK_2026"

    def __init__(self, log_dir: Path) -> None:
        self._log_dir = Path(log_dir)

    @property
    def name(self) -> str:
        return f"filesystem.{self._log_dir}"

    def run(self) -> HealthCheckResult:
        start = monotonic_timestamp_ms()
        tmp = self._log_dir / "_health_check.tmp"
        try:
            self._log_dir.mkdir(parents=True, exist_ok=True)

            tmp.write_bytes(self._SENTINEL)
            read_back = tmp.read_bytes()
            tmp.unlink()

            elapsed = monotonic_timestamp_ms() - start
            if read_back == self._SENTINEL:
                return HealthCheckResult(
                    name=self.name, passed=True,
                    message=f"Diretório '{self._log_dir}' gravável e legível",
                    elapsed_ms=elapsed,
                    context={"path": str(self._log_dir)},
                )
            return HealthCheckResult(
                name=self.name, passed=False,
                message="Conteúdo lido difere do escrito (possível corrupção de FS)",
                elapsed_ms=elapsed,
            )
        except Exception as exc:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass
            return HealthCheckResult(
                name=self.name, passed=False,
                message=f"Falha de filesystem: {exc}",
                elapsed_ms=monotonic_timestamp_ms() - start,
                context={"path": str(self._log_dir)},
            )


# ---------------------------------------------------------------------------
# Nível 2 — Comunicação (loopback)
# ---------------------------------------------------------------------------

class CommunicationLoopbackHealthCheck(IHealthCheck):
    """
    Verifica o pipeline completo de comunicação via LoopbackTransport.

    Pipeline testado:
      Message → serialize → encode_frame → LoopbackTransport.send()
      → LoopbackTransport.receive() → decode_frame → deserialize → Message

    Confirma que framing, CRC, serialização e transporte operam
    corretamente de ponta a ponta, sem hardware físico.
    """

    @property
    def name(self) -> str:
        return "communication.loopback_roundtrip"

    def run(self) -> HealthCheckResult:
        start = monotonic_timestamp_ms()
        try:
            from dataclasses import asdict

            serializer = MessageSerializer()
            original = Message(
                origin=MessageOrigin.PI5,
                destination=MessageOrigin.PI_ZERO,
                command=CommandType.MOVE,
                payload=asdict(MoveCommand(200.0, 0.0)),
                priority=MessagePriority.HIGH,
            )

            a, b = LoopbackTransport.create_pair()
            a.connect()
            b.connect()
            a.send(serializer.serialize(original))
            raw = b.receive(timeout_ms=500)
            a.disconnect()
            b.disconnect()

            if raw is None:
                return HealthCheckResult(
                    name=self.name, passed=False,
                    message="Nenhum dado recebido no loopback dentro do timeout",
                    elapsed_ms=monotonic_timestamp_ms() - start,
                )

            restored = serializer.deserialize(raw)
            if restored.command != original.command or restored.message_id != original.message_id:
                return HealthCheckResult(
                    name=self.name, passed=False,
                    message="Mensagem recebida difere da enviada (corrupção no pipeline)",
                    elapsed_ms=monotonic_timestamp_ms() - start,
                )

            return HealthCheckResult(
                name=self.name, passed=True,
                message="Pipeline completo de comunicação verificado",
                elapsed_ms=monotonic_timestamp_ms() - start,
            )
        except Exception as exc:
            return HealthCheckResult(
                name=self.name, passed=False,
                message=f"Exceção no pipeline de comunicação: {exc}",
                elapsed_ms=monotonic_timestamp_ms() - start,
            )


# ---------------------------------------------------------------------------
# Nível 3 — Temporização
# ---------------------------------------------------------------------------

class TimingHealthCheck(IHealthCheck):
    """
    Verifica se o relógio monotônico tem resolução e precisão mínimas.

    O laço de controle a 100 Hz requer resolução de ao menos 1 ms
    (``time.monotonic_ns()`` garante resolução sub-ms em Linux/ARM).
    Este check detecta cenários onde a virtualização ou configuração
    anômala do kernel degradaria o scheduler abaixo do limiar mínimo.
    """

    MIN_RESOLUTION_US: int = 1000   # 1 ms em µs
    SAMPLE_ITERATIONS: int = 100

    @property
    def name(self) -> str:
        return "timing.monotonic_resolution"

    def run(self) -> HealthCheckResult:
        import time
        start = monotonic_timestamp_ms()
        deltas_ns: list[int] = []

        t0 = time.monotonic_ns()
        for _ in range(self.SAMPLE_ITERATIONS):
            t1 = time.monotonic_ns()
            delta = t1 - t0
            if delta > 0:
                deltas_ns.append(delta)
            t0 = t1

        elapsed = monotonic_timestamp_ms() - start
        if not deltas_ns:
            return HealthCheckResult(
                name=self.name, passed=False,
                message="Relógio monotônico não avançou em nenhuma iteração",
                elapsed_ms=elapsed,
            )

        min_ns = min(deltas_ns)
        avg_ns = sum(deltas_ns) / len(deltas_ns)
        min_us = min_ns / 1000

        if min_us > self.MIN_RESOLUTION_US:
            return HealthCheckResult(
                name=self.name, passed=False,
                message=(
                    f"Resolução do relógio insuficiente: min={min_us:.1f} µs "
                    f"(limite={self.MIN_RESOLUTION_US} µs)"
                ),
                elapsed_ms=elapsed,
                context={"min_us": round(min_us, 2), "avg_ns": round(avg_ns)},
            )

        return HealthCheckResult(
            name=self.name, passed=True,
            message=f"Resolução OK: min={min_us:.2f} µs, avg={avg_ns/1000:.2f} µs",
            elapsed_ms=elapsed,
            context={"min_us": round(min_us, 2), "avg_ns": round(avg_ns)},
        )



# ============================================================================
# ORIGEM: software/diagnostics/diagnostics_reporter.py
# ============================================================================
"""
DiagnosticsReporter — gerador de relatórios de diagnóstico em múltiplos formatos.

Padrão: Builder / Report Object
---------------------------------
O reporter não executa verificações (responsabilidade do SelfTest); apenas
transforma um SelfTestReport em representações alternativas:
  - Texto estruturado (para display no terminal ou no LCD do robô);
  - JSON persistido em arquivo (para análise pós-competição via log_viewer);
  - Publicação de resumo no barramento (para o módulo de telemetria).

A separação entre EXECUÇÃO (SelfTest) e APRESENTAÇÃO (DiagnosticsReporter)
segue o princípio Single Responsibility (SOLID-S): adicionar um novo formato
de saída (ex.: CSV para importação em Excel) não requer alteração do SelfTest,
e vice-versa.
"""

import json
from pathlib import Path
from typing import TYPE_CHECKING


class DiagnosticsReporter:
    """Formata e persiste relatórios de diagnóstico em múltiplos destinos."""

    __slots__ = ("_logger",)

    def __init__(self, logger: "ILogger") -> None:
        self._logger = logger

    def log_report(self, report: "SelfTestReport") -> None:
        """Registra o resumo do relatório no logger."""
        if report.all_passed:
            self._logger.info(
                "Self-test: todas as verificações aprovadas",
                aprovadas=report.pass_count,
                tempo_total_ms=report.total_elapsed_ms,
            )
        else:
            self._logger.error(
                "Self-test: verificações reprovadas",
                aprovadas=report.pass_count,
                reprovadas=report.fail_count,
                falhas=[r.name for r in report.failed_checks],
            )
            for r in report.failed_checks:
                self._logger.error(
                    f"FALHA: {r.name}",
                    mensagem=r.message,
                    elapsed_ms=r.elapsed_ms,
                )

    def save_to_file(self, report: "SelfTestReport", path: Path) -> None:
        """Persiste o relatório completo como JSON estruturado."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as fh:
            json.dump(report.to_dict(), fh, indent=2, ensure_ascii=True)
        self._logger.info(
            "Relatório de diagnóstico salvo",
            path=str(path),
            all_passed=report.all_passed,
        )

    def publish_summary(self, report: "SelfTestReport", bus: "IMessageBus") -> None:
        """Publica um dicionário resumido no Topics.DIAGNOSTICS."""
        bus.publish(Topics.DIAGNOSTICS, {
            "type":       "self_test_summary",
            "all_passed": report.all_passed,
            "pass_count": report.pass_count,
            "fail_count": report.fail_count,
            "total":      report.total,
            "elapsed_ms": report.total_elapsed_ms,
        })



# ============================================================================
# ORIGEM: software/watchdog/safe_state_handler.py
# ============================================================================
"""
Handlers de estado seguro — acionados pelo Watchdog em emergência.

Padrão: Chain of Responsibility + Strategy
-------------------------------------------
ISafeStateHandler define o contrato (Strategy) de uma ação de segurança;
CompositeSafeStateHandler os encadeia (Chain of Responsibility). Isso
permite construir políticas de segurança compostas sem alterar o Watchdog:

    watchdog.register_handler(
        CompositeSafeStateHandler(
            LoggingSafeStateHandler(logger),          # sempre primeiro
            PublishEmergencyStopHandler(bus),         # notifica outros módulos
            CallableHandler(motor_driver.stop),        # Para 3: motores
        )
    )

Ordem de execução e tolerância a falhas
-----------------------------------------
Os handlers são executados em ordem de registro. Cada handler é executado
independentemente: uma falha em ``LoggingSafeStateHandler`` (ex.: disco cheio)
não impede a execução de ``CallableHandler`` (parar motores). Esta tolerância
a falhas é CRÍTICA: a ação mais importante (parar motores) não pode ser
bloqueada pela falha de uma ação secundária (escrever no log).

Fail-safe por design
---------------------
O comportamento de todos os handlers deve ser conservador (fail-safe):
em caso de dúvida, preferir a ação mais restritiva. Por exemplo, se o
handler não consegue determinar o estado atual dos motores, deve parar
todos igualmente, mesmo que isso interrompa uma manobra em andamento.
Isso alinha com o princípio de segurança aplicado ao regulamento OBR,
que exige comportamento determinístico e previsível do robô autônomo.
"""

from abc import ABC, abstractmethod
from typing import Callable, Any, TYPE_CHECKING

class ISafeStateHandler(ABC):
    """
    Contrato de ação de segurança acionada em emergência.

    Implementações DEVEM ser idempotentes: chamar handle() múltiplas vezes
    deve produzir o mesmo resultado seguro, sem erros na segunda chamada.
    """

    @abstractmethod
    def handle(self, reason: str) -> None:
        """
        Executa a ação de segurança.

        Args:
            reason: Descrição da causa da emergência, para logging/auditoria.
        """


class LoggingSafeStateHandler(ISafeStateHandler):
    """
    Registra o evento de emergência em nível CRITICAL via ILogger.

    Deve ser o PRIMEIRO handler registrado: garante que qualquer
    situação de emergência seja persistida antes que outras ações
    possam falhar silenciosamente.
    """

    __slots__ = ("_logger",)

    def __init__(self, logger: "ILogger") -> None:
        self._logger = logger

    def handle(self, reason: str) -> None:
        self._logger.critical(
            "═══ PARADA DE EMERGÊNCIA ACIONADA ═══",
            motivo=reason,
            acao="sistema em estado seguro",
        )


class PublishEmergencyStopHandler(ISafeStateHandler):
    """
    Publica Topics.EMERGENCY_STOP no barramento para notificar todos os módulos.

    Módulos subscritores (ex.: display, telemetry, navigation) podem
    reagir ao evento sem acoplamento direto ao Watchdog.
    """

    __slots__ = ("_bus",)

    def __init__(self, bus: "IMessageBus") -> None:
        self._bus = bus

    def handle(self, reason: str) -> None:
        event = WatchdogTriggeredEvent(source="watchdog.safe_state", reason=reason)
        self._bus.publish(Topics.EMERGENCY_STOP, event)


class CallableHandler(ISafeStateHandler):
    """
    Adapta qualquer callable(reason: str) → None para a interface ISafeStateHandler.

    Permite integrar funções existentes sem criar subclasses:
        watchdog.register_handler(CallableHandler(lambda r: motors.stop()))
        watchdog.register_handler(CallableHandler(grabber.release))
    """

    __slots__ = ("_callback",)

    def __init__(self, callback: Callable[[str], None]) -> None:
        self._callback = callback

    def handle(self, reason: str) -> None:
        self._callback(reason)


class CompositeSafeStateHandler(ISafeStateHandler):
    """
    Executa múltiplos handlers sequencialmente com isolamento de falhas.

    Cada handler é executado mesmo que os anteriores falhem. Exceções
    são suprimidas por design — a ausência de logging aqui é proposital:
    logar dentro do handler de emergência poderia causar recursão infinita
    se o log falhar.
    """

    __slots__ = ("_handlers",)

    def __init__(self, *handlers: ISafeStateHandler) -> None:
        self._handlers: list[ISafeStateHandler] = list(handlers)

    def add(self, handler: ISafeStateHandler) -> "CompositeSafeStateHandler":
        """Adiciona um handler ao final da cadeia. Retorna self para encadeamento."""
        self._handlers.append(handler)
        return self

    def handle(self, reason: str) -> None:
        for handler in self._handlers:
            try:
                handler.handle(reason)
            except Exception:
                pass  # isolamento: falha de um handler não bloqueia os seguintes



# ============================================================================
# ORIGEM: software/watchdog/watchdog.py
# ============================================================================
"""
Watchdog — guarda de segurança do sistema de controle autônomo.

Posição na arquitetura
-----------------------
O Watchdog é a última linha de defesa antes de um comportamento
indefinido do robô. Sua posição na pilha de chamadas reflete a
hierarquia de segurança:

  HeartbeatMonitor  → detecta ausência de heartbeat
        ↓ publica WatchdogTriggeredEvent em Topics.WATCHDOG_TRIGGERED
  Watchdog          → reage ao evento, chama handlers, publica EMERGENCY_STOP
        ↓ chama ISafeStateHandler registrados
  Motor drivers     → param imediatamente (Fase 3)
  Servos            → retornam à posição segura (Fase 3)

Fundamentos de segurança: Fail-Safe vs. Fail-Secure
------------------------------------------------------
O Watchdog implementa a estratégia Fail-Safe: em caso de falha, o
sistema vai para o estado mais restritivo possível (robô parado, motores
desligados). Isto contrasta com Fail-Secure (manter operação parcial),
que seria inadequado para um robô físico autônomo sem supervisão humana.

O regulamento OBR exige autonomia total — nenhuma intervenção humana
durante a tentativa. Um Fail-Safe bem implementado garante que:
  1. Uma falha de comunicação Pi5 → Pi Zero cause parada imediata,
     não comportamento errático (robô continua na última velocidade);
  2. Um bug no Decision Engine não cause dano físico ao robô ou à arena.

Thread-safety do Watchdog
---------------------------
O Watchdog pode ter ``trigger()`` chamado simultaneamente por:
  - A thread do HeartbeatMonitor (via callback do barramento);
  - O código da aplicação (trigger manual em situação de emergência detectada);
  - Outros módulos que publicam em Topics.WATCHDOG_TRIGGERED.

O ``threading.Lock`` protege o estado interno (_trigger_count, _armed,
_handlers) para que múltiplas chamadas simultâneas sejam idempotentes.

Referência: Laprie, J.C. (1992). "Dependability: Basic Concepts and
Terminology". Springer. — Define formalmente fail-safe, fail-secure
e os atributos de dependability (reliability, availability, safety).
"""

import threading
from typing import TYPE_CHECKING


class Watchdog:
    """
    Subscreve ao barramento, detecta WatchdogTriggeredEvent e aciona
    os handlers de estado seguro registrados.

    Ciclo de vida:
        watchdog = Watchdog(bus, logger)
        watchdog.register_handler(LoggingSafeStateHandler(logger))
        watchdog.register_handler(CallableHandler(motors.stop_all))
        watchdog.arm()          # início da missão
        # ... robô opera ...
        watchdog.disarm()       # fim da missão (shutdown ordenado)
    """

    __slots__ = (
        "_bus",
        "_logger",
        "_handlers",
        "_armed",
        "_trigger_count",
        "_lock",
    )

    def __init__(self, bus: "IMessageBus", logger: "ILogger") -> None:
        self._bus = bus
        self._logger = logger
        self._handlers: list[ISafeStateHandler] = []
        self._armed: bool = False
        self._trigger_count: int = 0
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Configuração
    # ------------------------------------------------------------------

    def register_handler(self, handler: ISafeStateHandler) -> "Watchdog":
        """
        Registra um handler de estado seguro.

        Returns:
            self — permite encadeamento fluente:
            watchdog.register_handler(h1).register_handler(h2)
        """
        with self._lock:
            self._handlers.append(handler)
        return self

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------

    def arm(self) -> None:
        """
        Ativa o monitoramento. Idempotente.

        Deve ser chamado APÓS registrar todos os handlers e ANTES de
        iniciar a emissão de heartbeats — caso contrário, um falso
        WatchdogTriggeredEvent poderia ser disparado durante a inicialização.
        """
        with self._lock:
            if self._armed:
                return
            self._armed = True

        self._bus.subscribe(Topics.WATCHDOG_TRIGGERED, self._on_watchdog_triggered)
        self._logger.info(
            "Watchdog armado",
            handlers_registrados=len(self._handlers),
        )

    def disarm(self) -> None:
        """
        Desativa o monitoramento. Idempotente.

        Deve ser chamado durante o shutdown ordenado (estado STOP ou FINISH)
        para evitar disparos espúrios durante o desligamento dos subsistemas.
        """
        self._bus.unsubscribe(Topics.WATCHDOG_TRIGGERED, self._on_watchdog_triggered)
        with self._lock:
            self._armed = False
        self._logger.info("Watchdog desarmado")

    def trigger(self, reason: str = "acionamento manual") -> None:
        """
        Aciona o estado de segurança programaticamente.

        Útil para testes, para handlers de botão de emergência físico
        (a ser conectado ao GPIO na Fase 3) ou para o Decision Engine
        sinalizar uma condição irrecuperável detectada por software.

        Args:
            reason: Descrição da causa — registrada no log e repassada
                    a todos os handlers.
        """
        self._execute_safe_state(reason, source="watchdog.manual_trigger")

    # ------------------------------------------------------------------
    # Propriedades de inspeção
    # ------------------------------------------------------------------

    @property
    def is_armed(self) -> bool:
        with self._lock:
            return self._armed

    @property
    def trigger_count(self) -> int:
        """Número de vezes que o estado de segurança foi acionado."""
        with self._lock:
            return self._trigger_count

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _on_watchdog_triggered(self, event: WatchdogTriggeredEvent) -> None:
        """Callback do barramento — recebe WatchdogTriggeredEvent."""
        self._execute_safe_state(event.reason, source=event.source)

    def _execute_safe_state(self, reason: str, source: str) -> None:
        """
        Núcleo do Watchdog: incrementa contador, loga, publica EMERGENCY_STOP
        e chama todos os handlers registrados com isolamento de falhas.
        """
        with self._lock:
            self._trigger_count += 1
            count = self._trigger_count
            handlers = list(self._handlers)  # snapshot atômico

        self._logger.critical(
            "WATCHDOG ACIONADO — INICIANDO PARADA DE EMERGÊNCIA",
            motivo=reason,
            fonte=source,
            acionamento_numero=count,
        )

        # Publica Topics.EMERGENCY_STOP para notificar todos os módulos subscritores
        emergency_event = WatchdogTriggeredEvent(
            source="watchdog",
            reason=reason,
        )
        self._bus.publish(Topics.EMERGENCY_STOP, emergency_event)

        # Executa handlers com isolamento de falhas — um handler com bug
        # NÃO deve impedir os seguintes de executar (ex.: parar motores)
        for handler in handlers:
            try:
                handler.handle(reason)
            except Exception as exc:
                # NÃO usamos self._logger aqui para evitar recursão
                # caso o LoggingSafeStateHandler seja o que falhou
                print(f"[WATCHDOG][ERRO] Handler {type(handler).__name__} falhou: {exc}")



# ============================================================================
# ORIGEM: firmware/raspberry_pi_zero/drivers/huskylens_driver.py
# ============================================================================
"""
HuskyLensDriver — driver para a câmera de IA HuskyLens (DFROBOT SEN0305).

Protocolo de comunicação HUSKYLENS
-------------------------------------
A HuskyLens usa um protocolo binário proprietário da DFROBOT que pode
ser tunelado sobre UART ou I²C. Esta implementação usa I²C (endereço
padrão 0x32), mais robusto a ruído elétrico no ambiente do robô.

Formato do pacote (request e response):
  [0x55][0xAA][0x11][LEN][CMD][DATA(LEN bytes)][CHECKSUM]
  CHECKSUM = (sum de todos os bytes anteriores) mod 256

Comandos relevantes ao projeto:
  0x20 COMMAND_REQUEST          → solicita blocos/setas reconhecidas
  0x2C COMMAND_REQUEST_KNOCK    → ping (verifica se a câmera responde)
  0x2D COMMAND_REQUEST_ALGORITHM→ define o algoritmo ativo

Respostas:
  0x29 COMMAND_RETURN_FRAME     → cabeçalho com contagem (blocks, arrows)
  0x2A COMMAND_RETURN_BLOCK     → bloco detectado (10 bytes de dados)
  0x2B COMMAND_RETURN_ARROW     → seta detectada (10 bytes de dados)
  0x2E COMMAND_RETURN_OK        → ACK do comando anterior

Algoritmos suportados:
  0x00 FACE_RECOGNITION
  0x01 OBJECT_TRACKING
  0x02 OBJECT_RECOGNITION
  0x03 LINE_TRACKING           ← principal para seguimento de linha
  0x04 COLOR_RECOGNITION
  0x05 TAG_RECOGNITION

Referência: DFROBOT HUSKYLENS Communication Protocol v1.0.1,
https://wiki.dfrobot.com/HUSKYLENS_V1.0_SKU_SEN0305

Camada de I²C
--------------
A leitura em I²C segue o padrão "register tunneling": o controlador
escreve o pacote de request no registrador 0x00 da HuskyLens e depois
lê a resposta do mesmo registrador. O protocolo é half-duplex por design
— não há leitura simultânea à escrita.
"""

import struct
from typing import Any, TYPE_CHECKING


class HuskyLensDriver(ISensorDriver):
    """
    Driver para HuskyLens via I²C com suporte a múltiplos algoritmos.

    Injeção de dependência: recebe I2CTransport em vez de criar smbus2
    diretamente, o que permite substituição por mock em testes sem hardware.

    Uso:
        transport = I2CTransport(bus_number=1, device_address=0x32)
        driver = HuskyLensDriver(transport)
        driver.initialize()
        blocks = driver.read()
    """

    # Constantes do protocolo
    _HEADER     = bytes([0x55, 0xAA, 0x11])
    _CMD_REQUEST    = 0x20
    _CMD_KNOCK      = 0x2C
    _CMD_ALGORITHM  = 0x2D
    _RESP_FRAME     = 0x29
    _RESP_BLOCK     = 0x2A
    _RESP_ARROW     = 0x2B
    _RESP_OK        = 0x2E

    # Algoritmos
    ALGO_LINE_TRACKING    = 0x03
    ALGO_OBJECT_TRACKING  = 0x01
    ALGO_COLOR_RECOGNITION= 0x04

    # Dimensões de tela (320×240 pixels para normalização)
    SCREEN_WIDTH  = 320
    SCREEN_HEIGHT = 240

    def __init__(self, transport: "I2CTransport") -> None:
        self._transport = transport
        self._algorithm = self.ALGO_LINE_TRACKING
        self._initialized = False

    # ------------------------------------------------------------------
    # ISensorDriver
    # ------------------------------------------------------------------

    @property
    def sensor_id(self) -> SensorID:
        return SensorID.HUSKYLENS

    def read(self) -> list[HuskyLensBlock]:
        """
        Solicita e retorna a lista de blocos atualmente reconhecidos.

        Returns:
            Lista de HuskyLensBlock detectados. Vazia se nenhum objeto
            foi reconhecido no frame atual.

        Raises:
            SensorException: Se a câmera não responder corretamente.
        """
        if not self._initialized:
            self.initialize()

        self._send_command(self._CMD_REQUEST)
        return self._read_frame()

    def calibrate(self) -> None:
        """
        Solicita re-aprendizado dos IDs configurados via interface da câmera.
        Na HuskyLens, o treinamento é feito na própria câmera (botão físico);
        este método apenas confirma a câmera operacional e define o algoritmo.
        """
        self.initialize()

    def is_healthy(self) -> bool:
        """Envia KNOCK e verifica se a câmera responde com OK."""
        try:
            self._send_command(self._CMD_KNOCK)
            response = self._read_raw_packet()
            return len(response) >= 6 and response[4] == self._RESP_OK
        except Exception:
            return False

    # ------------------------------------------------------------------
    # API adicional
    # ------------------------------------------------------------------

    def initialize(self) -> None:
        """Abre o transporte I²C e define o algoritmo ativo."""
        self._transport.connect()
        self.set_algorithm(self._algorithm)
        self._initialized = True

    def set_algorithm(self, algorithm: int) -> None:
        """
        Define o algoritmo de IA ativo na HuskyLens.

        Args:
            algorithm: Constante ALGO_* desta classe (ex.: ALGO_LINE_TRACKING).
        """
        self._algorithm = algorithm
        self._send_command(self._CMD_ALGORITHM, bytes([algorithm, 0x00]))

    # ------------------------------------------------------------------
    # Protocolo interno
    # ------------------------------------------------------------------

    def _build_packet(self, cmd: int, data: bytes = b"") -> bytes:
        """Monta um pacote de request com CHECKSUM."""
        length = len(data)
        body = self._HEADER + bytes([length, cmd]) + data
        checksum = sum(body) & 0xFF
        return body + bytes([checksum])

    def _send_command(self, cmd: int, data: bytes = b"") -> None:
        """Escreve um pacote de comando no registrador 0x00 da HuskyLens."""
        packet = self._build_packet(cmd, data)
        # I²C tunneling: primeiro byte = endereço de registrador
        try:
            self._transport.send(bytes([0x00]) + packet)
        except Exception as exc:
            raise SensorException(
                "Falha ao enviar comando para HuskyLens",
                context={"cmd": hex(cmd), "erro": str(exc)},
            ) from exc

    def _read_raw_packet(self, max_bytes: int = 128) -> bytes:
        """Lê um pacote de resposta bruto do registrador 0x00."""
        try:
            return self._transport.read_register(0x00, max_bytes)
        except Exception as exc:
            raise SensorTimeoutException(
                "HuskyLens não respondeu dentro do prazo",
                context={"erro": str(exc)},
            ) from exc

    def _read_frame(self) -> list[HuskyLensBlock]:
        """
        Interpreta a resposta completa da HuskyLens:
        1. Pacote FRAME com contagem de blocos e setas
        2. N pacotes BLOCK com coordenadas e IDs
        """
        try:
            raw = self._read_raw_packet(max_bytes=256)
        except SensorTimeoutException:
            return []

        if len(raw) < 10:
            return []

        blocks: list[HuskyLensBlock] = []
        offset = 0
        ts = monotonic_timestamp_ms()

        while offset + 6 <= len(raw):
            # Verifica header
            if raw[offset:offset+3] != self._HEADER:
                offset += 1
                continue

            pkt_len = raw[offset + 3]
            pkt_cmd = raw[offset + 4]
            data_end = offset + 5 + pkt_len

            if data_end + 1 > len(raw):
                break

            data = raw[offset + 5: data_end]

            if pkt_cmd == self._RESP_BLOCK and len(data) == 10:
                xc, yc, w, h, bid = struct.unpack_from("<HHHHH", data)
                blocks.append(HuskyLensBlock(
                    block_id=bid,
                    x_center=xc, y_center=yc,
                    width=w, height=h,
                    timestamp_ms=ts,
                ))

            offset = data_end + 1  # pula checksum

        return blocks



# ============================================================================
# ORIGEM: firmware/raspberry_pi_zero/drivers/qtr8a_driver.py
# ============================================================================
"""
QTR8ADriver — driver para o sensor óptico de refletância QTR-8A (Pololu #2459).

Arquitetura de leitura analógica no Raspberry Pi Zero 2W
----------------------------------------------------------
O Raspberry Pi Zero 2W não possui conversor analógico-digital (ADC) nativo.
Os 8 canais do QTR-8A (tensão analógica 0–3,3 V proporcional à refletância)
são lidos via MCP3008: ADC SPI de 8 canais, resolução de 10 bits (0–1023),
compatível com os 3,3 V do GPIO do Pi Zero.

Protocolo SPI do MCP3008 (modo single-ended)
----------------------------------------------
Cada transação SPI envia 3 bytes e recebe 3 bytes:
  TX: [0x01] [1000 xxxx] [0000 0000]   (start bit + channel select)
  RX: [don't care] [0000 00BB] [BBBB BBBB]

Onde B[9:0] = resultado de 10 bits:
  result = ((rx[1] & 0x03) << 8) | rx[2]

Canal i é selecionado por: tx[1] = 0x80 | (i << 4)

Calibração
-----------
A calibração segue o procedimento da biblioteca QTRSensors da Pololu:
  1. Fase WHITE: sensor sobre superfície branca → registra mínimos por canal
  2. Fase BLACK: sensor sobre linha preta    → registra máximos por canal
  Valor calibrado: (raw - min) / max(1, max - min), fixado em [0.0, 1.0]

Posição da linha
-----------------
Estimada via média ponderada (centroide) sobre as leituras calibradas:
  pesos = [-3500, -2500, -1500, -500, +500, +1500, +2500, +3500]
  pos   = Σ(peso[i] × calibrado[i]) / Σ(calibrado[i])
Intervalo resultante: [-3500, +3500], normalizado para [-1.0, +1.0].
Posição 0.0 = linha centralizada (setpoint do PID).

Referência: Pololu Corporation, "QTR Reflectance Sensor User Guide", 2023.
"""

from typing import TYPE_CHECKING


_N_CHANNELS = 8
_MAX_RAW    = 1023           # 10 bits
_LINE_THRESHOLD = 0.3        # valor calibrado mínimo para considerar presença de linha
_WEIGHTS    = (-3500, -2500, -1500, -500, 500, 1500, 2500, 3500)


class QTR8ADriver(ISensorDriver):
    """
    Driver para QTR-8A via MCP3008 (SPI).

    Injeção de dependência: recebe SPITransport em vez de instanciar
    spidev diretamente — habilita testes com StubSPITransport.
    """

    __slots__ = (
        "_spi", "_cal_min", "_cal_max",
        "_calibrated", "_calibration_samples",
    )

    def __init__(
        self,
        spi_transport: "SPITransport",
        calibration_samples: int = 200,
    ) -> None:
        self._spi = spi_transport
        self._cal_min: list[int] = [_MAX_RAW] * _N_CHANNELS
        self._cal_max: list[int] = [0]         * _N_CHANNELS
        self._calibrated = False
        self._calibration_samples = calibration_samples

    # ------------------------------------------------------------------
    # ISensorDriver
    # ------------------------------------------------------------------

    @property
    def sensor_id(self) -> SensorID:
        return SensorID.QTR8A

    def read(self) -> LineSensorArray:
        """
        Lê os 8 canais e retorna leituras normalizadas [0.0, 1.0].
        0.0 = superfície branca (alta refletância), 1.0 = linha preta.

        Raises:
            SensorException: Se a comunicação SPI falhar.
        """
        raw = self._read_raw()
        if self._calibrated:
            values = tuple(
                clamp(
                    (raw[i] - self._cal_min[i]) /
                    max(1, self._cal_max[i] - self._cal_min[i]),
                    0.0, 1.0,
                )
                for i in range(_N_CHANNELS)
            )
        else:
            # Sem calibração: normaliza pelo máximo possível
            values = tuple(v / _MAX_RAW for v in raw)
        return LineSensorArray(
            channel_values=values,
            timestamp_ms=monotonic_timestamp_ms(),
        )

    def calibrate(self) -> None:
        """
        Executa a fase de calibração por amostragem.

        O robô DEVE ser movido sobre branco e sobre a linha durante
        este processo (feito pela máquina de estados da Fase 5).
        Aqui apenas amostramos e armazenamos min/max por canal.

        Raises:
            SensorCalibrationException: Se não houver variação detectável
                entre amostras (sensor desconectado ou estático).
        """
        cal_min = [_MAX_RAW] * _N_CHANNELS
        cal_max = [0]        * _N_CHANNELS

        for _ in range(self._calibration_samples):
            raw = self._read_raw()
            for i in range(_N_CHANNELS):
                cal_min[i] = min(cal_min[i], raw[i])
                cal_max[i] = max(cal_max[i], raw[i])

        # Sanidade: ao menos um canal deve ter variado ≥ 50 (de 1023)
        max_variation = max(
            cal_max[i] - cal_min[i] for i in range(_N_CHANNELS)
        )
        if max_variation < 50:
            raise SensorCalibrationException(
                "QTR-8A: calibração insuficiente — variação máxima abaixo do limiar",
                context={"max_variation": max_variation, "limiar": 50},
            )

        self._cal_min = cal_min
        self._cal_max = cal_max
        self._calibrated = True

    def is_healthy(self) -> bool:
        """Verifica se ao menos um canal está respondendo com valor diferente de 0."""
        try:
            raw = self._read_raw()
            return any(v > 0 for v in raw)
        except Exception:
            return False

    # ------------------------------------------------------------------
    # API adicional
    # ------------------------------------------------------------------

    def estimate_line_position(self) -> float | None:
        """
        Retorna a posição estimada da linha em [-1.0, +1.0], ou None se perdida.

        Método: centroide ponderado sobre leituras calibradas.
        Setpoint do PID: 0.0 (linha no centro do array).
        """
        array = self.read()
        values = array.channel_values

        # Linha detectada se QUALQUER canal individual supera o limiar mínimo.
        # Verificar max() em vez de sum() < threshold×N é semanticamente correto:
        # com apenas 1–3 canais sobre a linha preta, sum() seria baixo mesmo com
        # leitura válida. max() identifica se ao menos um fotodiodo vê a linha.
        # (análogo ao critério de detecção do Pololu QTRSensors: canal ativo ≥ threshold)
        total = sum(values)
        if max(values) < _LINE_THRESHOLD or total == 0:
            return None  # Linha perdida

        weighted = sum(_WEIGHTS[i] * values[i] for i in range(_N_CHANNELS))
        raw_position = weighted / total            # [-3500, +3500]
        return clamp(raw_position / 3500.0, -1.0, 1.0)

    @property
    def is_calibrated(self) -> bool:
        return self._calibrated

    def reset_calibration(self) -> None:
        self._cal_min = [_MAX_RAW] * _N_CHANNELS
        self._cal_max = [0]        * _N_CHANNELS
        self._calibrated = False

    # ------------------------------------------------------------------
    # Internos: protocolo MCP3008
    # ------------------------------------------------------------------

    def _read_raw(self) -> tuple[int, ...]:
        """Lê os 8 canais do MCP3008 via SPI e retorna valores 0–1023."""
        try:
            self._spi.open()
            values = []
            for ch in range(_N_CHANNELS):
                # MCP3008 single-ended: tx = [start, (SGL=1 | channel<<4), 0]
                resp = self._spi.transfer([0x01, 0x80 | (ch << 4), 0x00])
                value = ((resp[1] & 0x03) << 8) | resp[2]
                values.append(value)
            return tuple(values)
        except Exception as exc:
            raise SensorException(
                "Falha na leitura SPI do QTR-8A (MCP3008)",
                context={"erro": str(exc)},
            ) from exc



# ============================================================================
# ORIGEM: firmware/raspberry_pi_zero/drivers/vl53l0x_driver.py
# ============================================================================
"""
VL53L0XDriver — driver para o sensor ToF VL53L0X (STMicroelectronics).

Princípio de funcionamento: Time-of-Flight (ToF)
--------------------------------------------------
O VL53L0X emite pulsos de laser infravermelho de 940 nm e mede o tempo
de retorno do eco (Time-of-Flight). Distância = (c × t) / 2, onde:
  c = 3 × 10⁸ m/s (velocidade da luz)
  t = tempo de voo medido internamente com resolução de ~1 ps
Alcance: 50–1200 mm em modo Single Ranging; precisão ±5% typical.

Protocolo I²C (endereço padrão: 0x29)
---------------------------------------
A sequência de medição única (Single Ranging) é:
  1. Escrever 0x01 em SYSRANGE_START (0x00) → inicia medição
  2. Aguardar RESULT_INTERRUPT_STATUS (0x13) bit 0 = 1 (medição completa)
  3. Ler 2 bytes em RESULT_RANGE_STATUS + 10 (0x1E) → distância em mm
  4. Limpar interrupção: escrever 0x01 em SYSTEM_INTERRUPT_CLEAR (0x0B)

A sequência de inicialização completa do VL53L0X envolve dezenas de
writes de calibração de fábrica — utilizamos o procedimento simplificado
da biblioteca oficial (ST Microelectronics, UM2039) que cobre os casos
de uso padrão com accuracy de ±5% sem calibração de campo.

Referência: ST Microelectronics, "VL53L0X API User Manual" (UM2039, 2016).
"""

import time
from typing import TYPE_CHECKING


# Registradores relevantes (notação da API oficial ST)
_REG_SYSRANGE_START         = 0x00
_REG_SYSTEM_INTERRUPT_CLEAR = 0x0B
_REG_RESULT_INTERRUPT_STATUS= 0x13
_REG_RESULT_RANGE_STATUS    = 0x14  # 12 bytes; distância nos bytes [10:12]
_REG_WHO_AM_I               = 0xC0  # deve retornar 0xEE

_MEASUREMENT_TIMEOUT_MS     = 100
_POLL_INTERVAL_S            = 0.005  # 5 ms entre polls


class VL53L0XDriver(ISensorDriver):
    """
    Driver para VL53L0X via I²C com modo Single Ranging.

    Para maior taxa de atualização, modo Continuous Ranging pode ser
    habilitado futuramente (write 0x02 em SYSRANGE_START) — não necessário
    a 100 Hz dado que a leitura ToF demora ~30 ms.
    """

    __slots__ = ("_transport", "_obstacle_threshold_mm", "_initialized")

    def __init__(
        self,
        transport: "I2CTransport",
        obstacle_threshold_mm: float = 80.0,
    ) -> None:
        self._transport = transport
        self._obstacle_threshold_mm = obstacle_threshold_mm
        self._initialized = False

    # ------------------------------------------------------------------
    # ISensorDriver
    # ------------------------------------------------------------------

    @property
    def sensor_id(self) -> SensorID:
        return SensorID.VL53L0X

    def read(self) -> DistanceReading:
        """
        Executa uma medição única e retorna a distância em mm.

        Returns:
            DistanceReading com distance_mm e is_valid=True se a medição
            foi bem-sucedida; is_valid=False se houve erro de ranging.
        """
        if not self._initialized:
            self.initialize()
        return self._single_ranging()

    def calibrate(self) -> None:
        """
        Para o VL53L0X, a calibração de fábrica já está gravada na NVMEM
        do dispositivo. Este método apenas confirma a inicialização.
        """
        self.initialize()

    def is_healthy(self) -> bool:
        """Verifica WHO_AM_I register (deve retornar 0xEE)."""
        try:
            data = self._transport.read_register(_REG_WHO_AM_I, 1)
            return len(data) >= 1 and data[0] == 0xEE
        except Exception:
            return False

    # ------------------------------------------------------------------
    # API adicional
    # ------------------------------------------------------------------

    def initialize(self) -> None:
        """Conecta o transporte I²C e executa sequência de boot do sensor."""
        self._transport.connect()
        # Sequência mínima: reset de interrupção e modo single ranging
        try:
            self._transport.send(bytes([_REG_SYSTEM_INTERRUPT_CLEAR, 0x01]))
        except Exception:
            pass  # Ignora se dispositivo já estava limpo
        self._initialized = True

    def is_obstacle_present(self) -> bool:
        """Atalho: retorna True se a distância medida < obstacle_threshold_mm."""
        reading = self.read()
        return reading.is_valid and reading.distance_mm < self._obstacle_threshold_mm

    # ------------------------------------------------------------------
    # Medição interna
    # ------------------------------------------------------------------

    def _single_ranging(self) -> DistanceReading:
        """Executa o ciclo completo de Single Ranging."""
        ts = monotonic_timestamp_ms()
        try:
            # 1) Inicia medição
            self._transport.send(bytes([_REG_SYSRANGE_START, 0x01]))

            # 2) Aguarda conclusão (poll bit 0 de RESULT_INTERRUPT_STATUS)
            deadline_ms = monotonic_timestamp_ms() + _MEASUREMENT_TIMEOUT_MS
            while monotonic_timestamp_ms() < deadline_ms:
                status = self._transport.read_register(_REG_RESULT_INTERRUPT_STATUS, 1)
                if status and (status[0] & 0x07):
                    break
                time.sleep(_POLL_INTERVAL_S)
            else:
                raise SensorTimeoutException(
                    "VL53L0X: timeout aguardando conclusão da medição",
                    context={"timeout_ms": _MEASUREMENT_TIMEOUT_MS},
                )

            # 3) Lê resultado (bytes 10 e 11 de RESULT_RANGE_STATUS)
            result_bytes = self._transport.read_register(_REG_RESULT_RANGE_STATUS, 12)
            distance_mm = float((result_bytes[10] << 8) | result_bytes[11])

            # 4) Limpa flag de interrupção
            self._transport.send(bytes([_REG_SYSTEM_INTERRUPT_CLEAR, 0x01]))

            return DistanceReading(
                distance_mm=distance_mm,
                timestamp_ms=ts,
                is_valid=distance_mm > 0,
            )

        except SensorTimeoutException:
            raise
        except Exception as exc:
            raise SensorException(
                "Falha na medição VL53L0X",
                context={"erro": str(exc)},
            ) from exc



# ============================================================================
# ORIGEM: firmware/raspberry_pi_zero/drivers/tcs34725_driver.py
# ============================================================================
"""
TCS34725Driver — driver para o sensor RGB+Clear TCS34725 (AMS AG).

Arquitetura de detecção de cor por integração de carga
--------------------------------------------------------
O TCS34725 contém quatro fotodiodos (R, G, B, Clear) com filtros de cor
Silicon-on-Insulator. Cada fotodiodo converte fótons em corrente, que é
integrada em um capacitor durante o tempo ATIME. O resultado é um valor
digital de 16 bits (0–65535) proporcional à irradiância incidente na
faixa espectral de cada filtro.

Parâmetros de configuração críticos
--------------------------------------
  ATIME (tempo de integração): 256 - (ATIME / 2.4 ms)
    24 ms → ATIME byte = 0xF6 → resolução moderada, adequada a 100 Hz
  GAIN: 1×, 4×, 16×, 60×
    4× é adequado para iluminação ambiente moderada (competição indoor)

Classificação de marcações da arena OBR (Resgate Nível 2)
-----------------------------------------------------------
  Preta  (saída do percurso):        baixo C, baixo R/G/B
  Prateada (entrada sala de resgate): alto C, R ≈ G ≈ B (neutro/branco)
  Vermelha (fim do percurso):         R >> G, R >> B
  Verde  (marcação de interseção):    G >> R, G >> B

A classificação usa razões relativas (R/C, G/C, B/C) em vez de valores
absolutos — mais robusta a variações de intensidade de iluminação ambiente.

Registradores relevantes (referência: AMS TCS3472 Datasheet, 2012)
---------------------------------------------------------------------
  0x00 | ENABLE   — bit 0: PON (power on), bit 1: AEN (ADC enable)
  0x01 | ATIME    — integration time control
  0x0F | CONTROL  — gain select (bits [1:0])
  0x12 | STATUS   — bit 0: AVALID (conversion complete)
  0x14 | CDATAL   — Clear data low byte
  0x16 | RDATAL   — Red data low byte
  0x18 | GDATAL   — Green data low byte
  0x1A | BDATAL   — Blue data low byte
  Cada canal: 2 bytes little-endian (L + H)

O bit CMD (0x80) deve ser ORed a cada endereço de registrador escrito.
"""

import time
from typing import TYPE_CHECKING


# Registradores (com CMD bit já aplicado)
_CMD = 0x80
_REG_ENABLE  = _CMD | 0x00
_REG_ATIME   = _CMD | 0x01
_REG_CONTROL = _CMD | 0x0F
_REG_STATUS  = _CMD | 0x12
_REG_CDATAL  = _CMD | 0x14   # 8 bytes: C_L, C_H, R_L, R_H, G_L, G_H, B_L, B_H

# Valores de configuração
_GAIN_4X  = 0x01
_ATIME_24MS = 0xF6    # 256 - (24/2.4) = 246 = 0xF6 → integração de 24 ms


class TCS34725Driver(ISensorDriver):
    """
    Driver para TCS34725 via I²C com classificação de cor para arena OBR.

    Atenção: o TCS34725 usa endereço padrão 0x29, mesmo que o VL53L0X.
    No hardware do projeto, devem estar em barramentos I²C distintos
    (i2c-1 para sensores de distância, i2c-3 para sensores de cor).
    """

    __slots__ = ("_transport", "_integration_time_s", "_thresholds", "_initialized")

    def __init__(
        self,
        transport: "I2CTransport",
        integration_time_ms: int = 24,
        gain: int = _GAIN_4X,
        color_thresholds: dict | None = None,
    ) -> None:
        self._transport = transport
        self._integration_time_s = integration_time_ms / 1000.0
        self._gain = gain
        self._thresholds = color_thresholds or {
            # Thresholds padrão (ajustar em calibração de campo)
            "silver_min_clear": 10000,   # prata: clear alto
            "black_max_clear":  3000,    # preto: clear baixo
            "red_ratio_min":    0.45,    # r/c > 0.45 → vermelho
            "green_ratio_min":  0.40,    # g/c > 0.40 → verde
        }
        self._initialized = False

    # ------------------------------------------------------------------
    # ISensorDriver
    # ------------------------------------------------------------------

    @property
    def sensor_id(self) -> SensorID:
        return SensorID.TCS34725

    def read(self) -> ColorReading:
        """
        Aguarda conversão e retorna leitura RGBC completa.

        Returns:
            ColorReading com valores R, G, B, Clear de 16 bits cada.
        """
        if not self._initialized:
            self.initialize()

        # Aguarda AVALID (STATUS bit 0)
        deadline_ms = monotonic_timestamp_ms() + 50
        while monotonic_timestamp_ms() < deadline_ms:
            status = self._transport.read_register(_REG_STATUS, 1)
            if status and (status[0] & 0x01):
                break
            time.sleep(0.003)

        # Lê 8 bytes: C(2), R(2), G(2), B(2)
        try:
            data = self._transport.read_register(_REG_CDATAL, 8)
            if len(data) < 8:
                raise SensorException("TCS34725: resposta incompleta", context={"bytes": len(data)})

            clear = (data[1] << 8) | data[0]
            red   = (data[3] << 8) | data[2]
            green = (data[5] << 8) | data[4]
            blue  = (data[7] << 8) | data[6]

            return ColorReading(
                red=red, green=green, blue=blue, clear=clear,
                timestamp_ms=monotonic_timestamp_ms(),
            )
        except SensorException:
            raise
        except Exception as exc:
            raise SensorException(
                "Falha na leitura TCS34725",
                context={"erro": str(exc)},
            ) from exc

    def calibrate(self) -> None:
        """Reinicializa o sensor com os parâmetros configurados."""
        self.initialize()

    def is_healthy(self) -> bool:
        """Verifica se o sensor retorna valor Clear > 0 com LED ativo."""
        try:
            reading = self.read()
            return reading.clear > 0
        except Exception:
            return False

    # ------------------------------------------------------------------
    # API adicional
    # ------------------------------------------------------------------

    def initialize(self) -> None:
        """Configura ENABLE, ATIME e GAIN."""
        self._transport.connect()
        self._transport.send(bytes([_REG_ATIME,   _ATIME_24MS]))
        self._transport.send(bytes([_REG_CONTROL, self._gain]))
        # PON + AEN
        self._transport.send(bytes([_REG_ENABLE, 0x03]))
        # Aguarda primeira integração
        time.sleep(self._integration_time_s * 1.1)
        self._initialized = True

    def classify(self, reading: ColorReading) -> LineColorMarker:
        """
        Classifica a leitura em um marcador de cor da arena OBR.

        Algoritmo baseado em razões relativas (r/c, g/c):
          - Razões são invariantes a mudanças de intensidade de iluminação,
            tornando a classificação robusta a diferentes arenas e horários.

        Returns:
            LineColorMarker correspondente ao padrão detectado.
        """
        t = self._thresholds
        c = reading.clear
        if c == 0:
            return LineColorMarker.NONE

        r_ratio = reading.red   / c
        g_ratio = reading.green / c

        if c < t["black_max_clear"]:
            return LineColorMarker.BLACK

        if c > t["silver_min_clear"] and abs(r_ratio - g_ratio) < 0.05:
            return LineColorMarker.SILVER

        if r_ratio > t["red_ratio_min"] and r_ratio > g_ratio * 1.5:
            return LineColorMarker.RED

        if g_ratio > t["green_ratio_min"] and g_ratio > r_ratio * 1.3:
            return LineColorMarker.GREEN

        return LineColorMarker.NONE



# ============================================================================
# ORIGEM: firmware/raspberry_pi_zero/pid/pid_controller.py
# ============================================================================
"""
PIDController — controlador PID com formulação ISA para seguimento de linha.

Formulação discreta adotada (ISA Standard PID)
------------------------------------------------
A forma paralela discreta (Euler progressivo):

  e[k]   = r[k] − y[k]                          (erro)
  P[k]   = Kp × e[k]
  I[k]   = I[k−1] + Ki × e[k] × Δt             (acumulador integral)
  D[k]   = −Kd × (y[k] − y[k−1]) / Δt         (derivada na MEDIÇÃO)
  u[k]   = clamp(P[k] + I[k] + D[k], u_min, u_max)

Decisões de design fundamentadas
----------------------------------

1. Derivada na MEDIÇÃO (não no ERRO):
   Quando o setpoint muda em degrau (ex.: curva detectada → novo setpoint),
   a derivada do ERRO teria uma spike impulsiva ("derivative kick"):
     D_erro = Kd × (e[k] − e[k−1]) / Δt
     se e[k−1] ≈ 0 e e[k] = 0.5 → D_kick = Kd × 0.5 / Δt → enorme
   Usando a derivada na medição −Kd × dy/dt, mudanças de setpoint não
   causam kicks, pois dy/dt é contínuo. (Åström & Wittenmark, 1997, §5.4)

2. Anti-windup por clamping condicional:
   Quando a saída u[k] satura, a integração é suspensa na direção da
   saturação. Condição de integração (Ziegler & Nichols, 1942):
     Integrar apenas se: NOT (u_saturated_high AND e[k] > 0)
                          AND NOT (u_saturated_low  AND e[k] < 0)
   Isso evita que o integrador acumule durante obstáculos (onde o motor
   está travado) e cause overshoot ao retomar o movimento.

3. Dead-band:
   Para erros |e| < dead_band, a saída é zero — elimina oscilações de
   pequena amplitude causadas por ruído de quantização do QTR-8A.
   Equivalente a uma zona morta (ANSI/ISA-5.1-2009, §3.3.43).

4. Δt variável medido:
   O período de amostragem real é medido em cada ciclo (não assumido
   constante). Isso é essencial em Linux não-RT, onde o scheduler pode
   causar jitter de ±2 ms no laço de 10 ms. Clampado em [1 ms, 50 ms]
   para evitar instabilidade por Δt muito grande após bloqueio do GC.

Sintonia por Ziegler-Nichols (resposta ao degrau)
----------------------------------------------------
1. Ki = Kd = 0; aumentar Kp até oscilação sustentada → Ku, Tu
2. Kp = 0.6 × Ku, Ti = Tu/2, Td = Tu/8
3. Ki = Kp/Ti, Kd = Kp × Td
Refinamento empírico em bancada obrigatório após esta etapa inicial.

Referências:
  Åström, K.J. & Wittenmark, B. (1997). Computer Controlled Systems.
  Prentice-Hall, 3ª ed., cap. 5.
  Ziegler, J.G. & Nichols, N.B. (1942). Optimum Settings for Automatic
  Controllers. Trans. ASME, 64, 759–768.
"""


# Limites de Δt para evitar instabilidade por jitter do scheduler Linux
_DT_MIN_S = 0.001   # 1 ms
_DT_MAX_S = 0.050   # 50 ms


class PIDController(IController):
    """
    Controlador PID discreto com derivada na medição e anti-windup por clamping.

    Uso típico (seguimento de linha):
        pid = PIDController(kp=0.45, ki=0.02, kd=0.08,
                            output_limits=(-100.0, 100.0))
        # No laço de controle (100 Hz):
        correction = pid.compute(
            setpoint=0.0,
            measured_value=qtr8a.estimate_line_position(),
            dt_s=0.010,
        )
        # correction → entrada do DifferentialController
    """

    __slots__ = (
        "_kp", "_ki", "_kd",
        "_output_min", "_output_max",
        "_dead_band",
        "_integral",
        "_prev_measurement",
        "_prev_output",
    )

    def __init__(
        self,
        kp: float,
        ki: float,
        kd: float,
        output_limits: tuple[float, float] = (-100.0, 100.0),
        dead_band: float = 0.0,
    ) -> None:
        """
        Args:
            kp: Ganho proporcional.
            ki: Ganho integral (1/Ti onde Ti é o tempo integral em segundos).
            kd: Ganho derivativo (Td, tempo derivativo em segundos).
            output_limits: (u_min, u_max) — limites de saturação da saída.
            dead_band: Zona morta simétrica em torno do erro zero.
        """
        self._kp = kp
        self._ki = ki
        self._kd = kd
        self._output_min, self._output_max = output_limits
        self._dead_band = dead_band
        self._integral: float = 0.0
        self._prev_measurement: float | None = None
        self._prev_output: float = 0.0

    # ------------------------------------------------------------------
    # IController
    # ------------------------------------------------------------------

    def compute(self, setpoint: float, measured_value: float, dt_s: float) -> float:
        """
        Calcula o sinal de controle u[k].

        Args:
            setpoint:       Valor desejado r[k] (ex.: 0.0 para linha centrada).
            measured_value: Valor medido y[k] (ex.: posição da linha em [-1,1]).
            dt_s:           Intervalo de tempo desde a última chamada em segundos.

        Returns:
            Sinal de controle u[k] dentro de output_limits.
        """
        # Clampa Δt para estabilidade numérica
        dt_s = clamp(dt_s, _DT_MIN_S, _DT_MAX_S)

        error = setpoint - measured_value

        # Dead-band: erro pequeno → output zero
        if abs(error) < self._dead_band:
            self._prev_measurement = measured_value
            self._prev_output = 0.0
            return 0.0

        # Termo proporcional
        p_term = self._kp * error

        # Termo derivativo na MEDIÇÃO (evita derivative kick)
        d_term = 0.0
        if self._prev_measurement is not None and dt_s > 0:
            d_term = -self._kd * (measured_value - self._prev_measurement) / dt_s

        # Anti-windup condicional: só integra se não saturado na direção do erro
        prev_saturated_high = self._prev_output >= self._output_max
        prev_saturated_low  = self._prev_output <= self._output_min
        can_integrate = not (prev_saturated_high and error > 0) and \
                        not (prev_saturated_low  and error < 0)

        if can_integrate and self._ki != 0.0:
            self._integral += error * dt_s

        i_term = self._ki * self._integral

        # Saída total e saturação
        output = clamp(p_term + i_term + d_term, self._output_min, self._output_max)

        self._prev_measurement = measured_value
        self._prev_output = output
        return output

    def reset(self) -> None:
        """Zera o estado interno: integrador, medição anterior e saída anterior."""
        self._integral = 0.0
        self._prev_measurement = None
        self._prev_output = 0.0

    # ------------------------------------------------------------------
    # Ajuste em tempo de execução (calibração rápida em competição)
    # ------------------------------------------------------------------

    def update_gains(self, kp: float, ki: float, kd: float) -> None:
        """
        Atualiza ganhos sem resetar o estado interno.
        Permite ajuste bumpless: a transição de ganhos não causa spike.
        """
        self._kp = kp
        self._ki = ki
        self._kd = kd

    # ------------------------------------------------------------------
    # Propriedades de inspeção
    # ------------------------------------------------------------------

    @property
    def gains(self) -> tuple[float, float, float]:
        """Retorna (kp, ki, kd) atuais."""
        return (self._kp, self._ki, self._kd)

    @property
    def integral_state(self) -> float:
        """Valor atual do acumulador integral — útil para diagnóstico."""
        return self._integral

    @property
    def output_limits(self) -> tuple[float, float]:
        return (self._output_min, self._output_max)



# ============================================================================
# ORIGEM: firmware/raspberry_pi_zero/pid/line_position_estimator.py
# ============================================================================
"""
LinePositionEstimator — fusão sensorial QTR-8A + HuskyLens para posição de linha.

Estratégia de fusão sensorial
-------------------------------
Dois sensores fornecem informação sobre a posição da linha:
  1. QTR-8A (óptico, alta frequência, 8 canais analógicos):
     - Taxa de atualização: ~1000 Hz (limitada pelo MCP3008 SPI)
     - Resolução: posição discreta em [-3500, +3500] (7 posições por mm)
     - Limitação: cego a gaps, lombadas > 2 cm e reflexos especulares
  2. HuskyLens (visão, baixa frequência, 1 canal semântico):
     - Taxa de atualização: ~15 Hz (limitada pelo processador interno)
     - Resolução: posição contínua no frame 320×240 px
     - Vantagem: detecta linha a distância (look-ahead), identifica curvas

A estratégia de fusão é um **filtro complementar** simplificado:
  pos_fused = α × pos_QTR + (1 − α) × pos_HuskyLens
  α = 0.85 (mais peso para QTR na maioria dos ciclos; ajustável)

Quando a HuskyLens não fornece dado recente (timeout > 3 ciclos), α = 1.0
(somente QTR). Quando o QTR perde a linha (None), α = 0.0 (somente HuskyLens).

Estado de perda de linha
-------------------------
Se ambos os sensores perdem a linha simultaneamente, o estimador retorna
None e o ControlLoop aciona a rotina de recovery (Fase 5).
O último valor válido é armazenado (``last_valid_position``) e publicado
no Topics.LINE_LOST para que o Decision Engine possa reagir.
"""

from dataclasses import dataclass



@dataclass(slots=True)
class LineEstimate:
    """Resultado consolidado da estimativa de posição da linha."""
    position: float | None          # [-1.0, +1.0] ou None se linha perdida
    confidence: float               # [0.0, 1.0] — qualidade da estimativa
    source: str                     # "qtr8a", "huskylens", "fused", "lost"
    qtr8a_position: float | None    # contribuição individual do QTR-8A
    huskylens_position: float | None # contribuição individual da HuskyLens


class LinePositionEstimator:
    """
    Funde leituras do QTR-8A e HuskyLens em uma estimativa de posição única.

    O estimador é stateful: mantém o último valor válido e o número de
    ciclos consecutivos sem leitura válida para calcular confiança.
    """

    __slots__ = (
        "_alpha", "_huskylens_timeout_cycles",
        "_last_valid_pos", "_cycles_lost",
        "_huskylens_age",
    )

    def __init__(
        self,
        qtr8a_weight: float = 0.85,
        huskylens_timeout_cycles: int = 3,
    ) -> None:
        """
        Args:
            qtr8a_weight: Peso do QTR-8A na fusão (0–1).
                          Peso da HuskyLens = 1 − qtr8a_weight.
            huskylens_timeout_cycles: Ciclos sem nova leitura da HuskyLens
                antes de ignorá-la na fusão.
        """
        self._alpha = clamp(qtr8a_weight, 0.0, 1.0)
        self._huskylens_timeout_cycles = huskylens_timeout_cycles
        self._last_valid_pos: float | None = None
        self._cycles_lost: int = 0
        self._huskylens_age: int = 9999   # ciclos desde última leitura HuskyLens

    def estimate(
        self,
        qtr8a_position: float | None,
        huskylens_position: float | None,
    ) -> LineEstimate:
        """
        Produz uma estimativa fundida da posição da linha.

        Args:
            qtr8a_position:      Posição estimada pelo QTR-8A ([-1,1] ou None).
            huskylens_position:  Posição estimada pela HuskyLens ([-1,1] ou None).
                                 Normalizada: (x_center / 320) × 2 − 1.

        Returns:
            LineEstimate com posição fundida e metadados de confiança.
        """
        # Atualiza idade da leitura HuskyLens
        if huskylens_position is not None:
            self._huskylens_age = 0
        else:
            self._huskylens_age += 1

        hl_valid = (huskylens_position is not None and
                    self._huskylens_age <= self._huskylens_timeout_cycles)
        qtr_valid = qtr8a_position is not None

        # --- Caso 1: Ambos válidos → fusão complementar ---
        if qtr_valid and hl_valid:
            alpha = self._alpha
            fused = lerp(huskylens_position, qtr8a_position, alpha)
            fused = clamp(fused, -1.0, 1.0)
            self._last_valid_pos = fused
            self._cycles_lost = 0
            return LineEstimate(
                position=fused,
                confidence=1.0,
                source="fused",
                qtr8a_position=qtr8a_position,
                huskylens_position=huskylens_position,
            )

        # --- Caso 2: Apenas QTR-8A ---
        if qtr_valid:
            self._last_valid_pos = qtr8a_position
            self._cycles_lost = 0
            confidence = 0.85
            return LineEstimate(
                position=qtr8a_position,
                confidence=confidence,
                source="qtr8a",
                qtr8a_position=qtr8a_position,
                huskylens_position=None,
            )

        # --- Caso 3: Apenas HuskyLens ---
        if hl_valid:
            self._last_valid_pos = huskylens_position
            self._cycles_lost = 0
            return LineEstimate(
                position=huskylens_position,
                confidence=0.60,
                source="huskylens",
                qtr8a_position=None,
                huskylens_position=huskylens_position,
            )

        # --- Caso 4: Linha perdida ---
        self._cycles_lost += 1
        return LineEstimate(
            position=None,
            confidence=0.0,
            source="lost",
            qtr8a_position=None,
            huskylens_position=None,
        )

    @property
    def last_valid_position(self) -> float | None:
        """Último valor de posição válido — usado pelo recovery da Fase 5."""
        return self._last_valid_pos

    @property
    def consecutive_lost_cycles(self) -> int:
        """Número de ciclos consecutivos com linha perdida."""
        return self._cycles_lost

    def reset(self) -> None:
        """Reinicia o estado do estimador."""
        self._last_valid_pos = None
        self._cycles_lost = 0
        self._huskylens_age = 9999



# ============================================================================
# ORIGEM: firmware/raspberry_pi_zero/actuators/motor_driver.py
# ============================================================================
"""
MotorDriver — driver de acionamento das esteiras por controle diferencial.

Hardware de referência: TB6612FNG (Toshiba)
--------------------------------------------
O TB6612FNG é um driver de motor DC de duplo canal com proteção contra
sobrecorrente. Interface com o Pi Zero:
  PWM_A  (GPIO) → Duty cycle de velocidade, canal esquerdo
  DIR_A  (GPIO) → Direção: HIGH = frente, LOW = ré
  PWM_B  (GPIO) → Duty cycle de velocidade, canal direito
  DIR_B  (GPIO) → Direção: HIGH = frente, LOW = ré
  STBY   (GPIO) → HIGH = ativo; LOW = standby (motores livres)

Controle PWM via Software (RPi.GPIO.PWM)
------------------------------------------
Hardware PWM no Pi Zero 2W: apenas GPIO12, GPIO13, GPIO18, GPIO19.
Para os demais pinos, usa-se Software PWM a 1000 Hz. O jitter do
software PWM (±50 µs em Linux sem RT-patch) é irrelevante para motores
DC em esteiras (inércia mecânica filtra variações < 2 ms).

Conversão percentual → duty cycle
------------------------------------
  speed_percent ∈ [−100, +100]
  |speed| → duty_cycle ∈ [0, 100] %
  sign(speed) → direção (DIR pin HIGH/LOW)
  speed = 0 → duty = 0 (freio ativo por curto-circuito de armadura)

Injeção de GPIO
----------------
Recebe o módulo GPIO como dependência para habilitar testes sem hardware:
  - Produção: gpio_module = RPi.GPIO (importado condicionalmente)
  - Teste:    gpio_module = MockGPIO() (incluso neste arquivo)

MockGPIO implementa a mesma API de RPi.GPIO sem hardware.
"""

from typing import Any, TYPE_CHECKING


try:
    import RPi.GPIO as _RPi_GPIO  # type: ignore[import]
    _GPIO_AVAILABLE = True
except (ImportError, RuntimeError):
    _RPi_GPIO = None
    _GPIO_AVAILABLE = False

_PWM_FREQUENCY_HZ = 1000


# ---------------------------------------------------------------------------
# Mock GPIO para testes sem hardware
# ---------------------------------------------------------------------------

class MockPWM:
    """Substituto de RPi.GPIO.PWM para testes sem hardware."""
    def __init__(self, pin: int, freq: int, gpio: "MockGPIO") -> None:
        self._pin = pin
        self._freq = freq
        self._gpio = gpio
        self._duty: float = 0.0
        self._started = False

    def start(self, duty: float) -> None:
        self._duty = duty
        self._started = True
        self._gpio._pwm_state[self._pin] = duty

    def ChangeDutyCycle(self, duty: float) -> None:
        self._duty = duty
        self._gpio._pwm_state[self._pin] = duty

    def stop(self) -> None:
        self._duty = 0.0
        self._started = False


class MockGPIO:
    """
    Implementação de Test Double (Meszaros, 2007) para RPi.GPIO.

    Registra todas as operações de GPIO em dicionários internos,
    permitindo assertivas nos testes sobre o estado dos pinos.
    """
    BCM = "BCM"
    OUT = "OUT"
    IN  = "IN"
    HIGH = True
    LOW  = False

    def __init__(self) -> None:
        self._pin_state: dict[int, bool] = {}
        self._pwm_state: dict[int, float] = {}
        self._setup_pins: dict[int, str] = {}

    def setmode(self, mode: str) -> None: pass
    def setwarnings(self, flag: bool) -> None: pass

    def setup(self, pin: int, mode: str) -> None:
        self._setup_pins[pin] = mode
        self._pin_state[pin] = False

    def output(self, pin: int, value: bool) -> None:
        self._pin_state[pin] = value

    def input(self, pin: int) -> bool:
        return self._pin_state.get(pin, False)

    def PWM(self, pin: int, frequency: int) -> MockPWM:
        return MockPWM(pin, frequency, self)

    def cleanup(self) -> None:
        self._pin_state.clear()
        self._pwm_state.clear()

    # Inspeção para testes
    def get_pin(self, pin: int) -> bool:
        return self._pin_state.get(pin, False)

    def get_duty(self, pin: int) -> float:
        return self._pwm_state.get(pin, 0.0)


# ---------------------------------------------------------------------------
# Driver de motor
# ---------------------------------------------------------------------------

class MotorDriver(IActuatorDriver):
    """
    Driver para duas esteiras diferenciais via TB6612FNG (ou equivalente).

    Cada canal (LEFT / RIGHT) tem um pino PWM e um pino de direção.
    """

    __slots__ = (
        "_gpio", "_left_pwm_pin", "_left_dir_pin",
        "_right_pwm_pin", "_right_dir_pin",
        "_stby_pin", "_max_speed_percent",
        "_pwm_left", "_pwm_right",
        "_current_speed_left", "_current_speed_right",
        "_initialized",
    )

    def __init__(
        self,
        left_pwm_pin: int,
        left_dir_pin: int,
        right_pwm_pin: int,
        right_dir_pin: int,
        stby_pin: int | None = None,
        max_speed_percent: float = 100.0,
        gpio_module: Any = None,
    ) -> None:
        """
        Args:
            left_pwm_pin / right_pwm_pin: Pinos PWM (software ou hardware).
            left_dir_pin / right_dir_pin: Pinos de direção.
            stby_pin: Pino STBY do TB6612FNG (None se não usado).
            max_speed_percent: Limita a velocidade máxima (útil em bancada).
            gpio_module: RPi.GPIO real ou MockGPIO para testes.
        """
        if gpio_module is None:
            if _GPIO_AVAILABLE:
                gpio_module = _RPi_GPIO
            else:
                gpio_module = MockGPIO()

        self._gpio = gpio_module
        self._left_pwm_pin   = left_pwm_pin
        self._left_dir_pin   = left_dir_pin
        self._right_pwm_pin  = right_pwm_pin
        self._right_dir_pin  = right_dir_pin
        self._stby_pin       = stby_pin
        self._max_speed_percent = clamp(max_speed_percent, 0.0, 100.0)
        self._pwm_left = None
        self._pwm_right = None
        self._current_speed_left  = 0.0
        self._current_speed_right = 0.0
        self._initialized = False

    # ------------------------------------------------------------------
    # IActuatorDriver
    # ------------------------------------------------------------------

    def execute(self, command: MotorSpeedCommand) -> None:
        """
        Executa um MotorSpeedCommand aplicando a velocidade ao canal especificado.

        Args:
            command: MotorSpeedCommand com channel (LEFT/RIGHT) e speed_percent.
        """
        if not self._initialized:
            self._initialize()

        speed = clamp(command.speed_percent, -self._max_speed_percent, self._max_speed_percent)

        if command.channel == MotorChannel.LEFT:
            self._set_channel(self._pwm_left, self._left_dir_pin, speed)
            self._current_speed_left = speed
        elif command.channel == MotorChannel.RIGHT:
            self._set_channel(self._pwm_right, self._right_dir_pin, speed)
            self._current_speed_right = speed
        else:
            raise ActuatorOutOfRangeException(
                f"Canal de motor inválido: {command.channel}",
                context={"channel": str(command.channel)},
            )

    def stop(self) -> None:
        """
        Parada de emergência: duty cycle 0 em ambas as esteiras.
        Idempotente — seguro de chamar múltiplas vezes.
        """
        if not self._initialized:
            return
        try:
            if self._pwm_left:
                self._pwm_left.ChangeDutyCycle(0)
            if self._pwm_right:
                self._pwm_right.ChangeDutyCycle(0)
            self._gpio.output(self._left_dir_pin,  False)
            self._gpio.output(self._right_dir_pin, False)
        except Exception as exc:
            raise ActuatorException("Falha na parada de emergência", context={"erro": str(exc)}) from exc
        self._current_speed_left  = 0.0
        self._current_speed_right = 0.0

    def get_status(self) -> dict:
        return {
            "left_speed_percent":  self._current_speed_left,
            "right_speed_percent": self._current_speed_right,
            "initialized":         self._initialized,
        }

    # ------------------------------------------------------------------
    # API adicional
    # ------------------------------------------------------------------

    def set_both(self, left: float, right: float) -> None:
        """Atalho para definir velocidade de ambas as esteiras de uma vez."""
        self.execute(MotorSpeedCommand(MotorChannel.LEFT,  left))
        self.execute(MotorSpeedCommand(MotorChannel.RIGHT, right))

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _initialize(self) -> None:
        self._gpio.setmode(self._gpio.BCM)
        self._gpio.setwarnings(False)
        for pin in (self._left_pwm_pin, self._left_dir_pin,
                    self._right_pwm_pin, self._right_dir_pin):
            self._gpio.setup(pin, self._gpio.OUT)
        if self._stby_pin is not None:
            self._gpio.setup(self._stby_pin, self._gpio.OUT)
            self._gpio.output(self._stby_pin, True)  # sai do standby
        self._pwm_left  = self._gpio.PWM(self._left_pwm_pin,  _PWM_FREQUENCY_HZ)
        self._pwm_right = self._gpio.PWM(self._right_pwm_pin, _PWM_FREQUENCY_HZ)
        self._pwm_left.start(0)
        self._pwm_right.start(0)
        self._initialized = True

    def _set_channel(self, pwm, dir_pin: int, speed_percent: float) -> None:
        direction = speed_percent >= 0
        duty      = abs(speed_percent)
        self._gpio.output(dir_pin, direction)
        pwm.ChangeDutyCycle(duty)



# ============================================================================
# ORIGEM: firmware/raspberry_pi_zero/actuators/servo_driver.py
# ============================================================================
"""
ServoDriver — driver para servomotores via PWM (50 Hz).

Protocolo RC PWM para servomotores
-------------------------------------
Servomotores padrão respondem a um sinal PWM de 50 Hz com o ângulo
determinado pelo pulse width (largura do pulso):
  0°   → 0.5 ms (duty cycle ≈ 2.5 % a 50 Hz)
  90°  → 1.5 ms (duty cycle ≈ 7.5 % a 50 Hz)
  180° → 2.5 ms (duty cycle ≈ 12.5% a 50 Hz)

Fórmula: duty(%) = (angle / 180.0) × 10.0 + 2.5

No projeto existem 4 servos na garra robótica:
  GRABBER_ELEVATION  → servo de elevação do braço
  GRABBER_HORIZONTAL → servo de translação horizontal
  GRABBER_CLAW_LEFT  → micro-servo de abertura (pinca esquerda)
  GRABBER_CLAW_RIGHT → micro-servo de abertura (pinça direita)

Mapeamento de canais a pinos GPIO está em config/servos.yaml.
"""

from typing import Any


_PWM_FREQ_HZ = 50
_DUTY_MIN     = 2.5    # 0°
_DUTY_MAX     = 12.5   # 180°


class ServoDriver(IActuatorDriver):
    """
    Driver genérico para um ou múltiplos servomotores via Software PWM.

    Uso:
        servo = ServoDriver(
            channels={ServoChannel.GRABBER_ELEVATION: 12,
                      ServoChannel.GRABBER_CLAW_LEFT: 16},
            angle_limits={ServoChannel.GRABBER_ELEVATION: (0.0, 120.0)},
        )
        servo.execute(ServoCommand(ServoChannel.GRABBER_ELEVATION, 90.0))
    """

    __slots__ = ("_gpio", "_channels", "_limits", "_pwm_objects", "_current_angles", "_initialized")

    def __init__(
        self,
        channels: dict[ServoChannel, int],
        angle_limits: dict[ServoChannel, tuple[float, float]] | None = None,
        gpio_module: Any = None,
    ) -> None:
        if gpio_module is None:
            try:
                import RPi.GPIO as _g  # type: ignore[import]
                gpio_module = _g
            except (ImportError, RuntimeError):
                gpio_module = MockGPIO()

        self._gpio = gpio_module
        self._channels = channels
        self._limits: dict[ServoChannel, tuple[float, float]] = angle_limits or {}
        self._pwm_objects: dict[ServoChannel, Any] = {}
        self._current_angles: dict[ServoChannel, float] = {}
        self._initialized = False

    # ------------------------------------------------------------------
    # IActuatorDriver
    # ------------------------------------------------------------------

    def execute(self, command: ServoCommand) -> None:
        if not self._initialized:
            self._initialize()

        if command.channel not in self._channels:
            raise ActuatorOutOfRangeException(
                f"Canal de servo não configurado: {command.channel}",
                context={"channel": str(command.channel)},
            )

        lo, hi = self._limits.get(command.channel, (0.0, 180.0))
        angle = clamp(command.angle_degrees, lo, hi)
        duty  = _DUTY_MIN + (angle / 180.0) * (_DUTY_MAX - _DUTY_MIN)

        try:
            self._pwm_objects[command.channel].ChangeDutyCycle(duty)
            self._current_angles[command.channel] = angle
        except Exception as exc:
            raise ActuatorException(
                f"Falha ao mover servo {command.channel.name}",
                context={"angle": angle, "duty": duty, "erro": str(exc)},
            ) from exc

    def stop(self) -> None:
        """Desliga o sinal PWM de todos os servos (posição mantida mecanicamente)."""
        for ch, pwm in self._pwm_objects.items():
            try:
                pwm.ChangeDutyCycle(0)
            except Exception:
                pass

    def get_status(self) -> dict:
        return dict(self._current_angles)

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _initialize(self) -> None:
        self._gpio.setmode(self._gpio.BCM)
        self._gpio.setwarnings(False)
        for ch, pin in self._channels.items():
            self._gpio.setup(pin, self._gpio.OUT)
            pwm = self._gpio.PWM(pin, _PWM_FREQ_HZ)
            pwm.start(0)
            self._pwm_objects[ch] = pwm
            lo, _ = self._limits.get(ch, (0.0, 180.0))
            self._current_angles[ch] = lo
        self._initialized = True



# ============================================================================
# ORIGEM: firmware/raspberry_pi_zero/controllers/differential_controller.py
# ============================================================================
"""
DifferentialController — cinemática inversa do acionamento diferencial.

Modelo cinemático
------------------
Para um robô com acionamento diferencial (dois motores independentes),
a relação entre velocidade de corpo rígido e velocidade de roda é:

  v_L = v − (ω × d / 2)
  v_R = v + (ω × d / 2)

Onde:
  v   = velocidade linear do centro do robô [mm/s]
  ω   = velocidade angular [rad/s] (positivo = anti-horário, vista de cima)
  d   = bitola das esteiras [mm] (distância entre centros das esteiras)
  v_L = velocidade da esteira esquerda [mm/s]
  v_R = velocidade da esteira direita  [mm/s]

Conversão para percentual de PWM:
  speed_percent_L = clamp(v_L / v_max, -1, 1) × 100
  speed_percent_R = clamp(v_R / v_max, -1, 1) × 100

Esta formulação pressupõe esteiras sem deslizamento (no-slip kinematics).
Para esteiras reais, o deslizamento lateral é compensado pelo laço PID
de seguimento de linha, que ajusta ω continuamente. A separação entre
controle de velocidade (feed-forward via DifferentialController) e
controle de posição (feedback via PID) é a separação clássica de
cascata de malhas (inner/outer loop cascade control).

Referência: Siegwart, R. & Nourbakhsh, I.R. (2004). Introduction to
Autonomous Mobile Robots. MIT Press, cap. 3.
"""

from dataclasses import dataclass



@dataclass(frozen=True, slots=True)
class WheelSpeeds:
    """Velocidades das rodas resultantes da cinemática inversa."""
    left_percent: float    # [-100, +100] %
    right_percent: float   # [-100, +100] %


class DifferentialController:
    """
    Converte comandos de velocidade (v, ω) em percentuais de PWM das esteiras.

    Tipicamente alimentado pelo DifferentialController com:
      v     = velocidade nominal de seguimento de linha (config)
      ω_pid = saída do PIDController (correction ∈ [-100, +100])
    """

    __slots__ = ("_track_gauge_mm", "_max_speed_mm_s")

    def __init__(
        self,
        track_gauge_mm: float,
        max_speed_mm_s: float = 450.0,
    ) -> None:
        """
        Args:
            track_gauge_mm:  Distância entre os centros das esteiras [mm].
            max_speed_mm_s:  Velocidade linear máxima [mm/s]; define a
                             escala do percentual de PWM.
        """
        self._track_gauge_mm = track_gauge_mm
        self._max_speed_mm_s = max_speed_mm_s

    def compute(
        self,
        linear_velocity_mm_s: float,
        angular_velocity_rad_s: float,
    ) -> WheelSpeeds:
        """
        Aplica a cinemática inversa diferencial.

        Args:
            linear_velocity_mm_s:    Velocidade linear desejada [mm/s].
            angular_velocity_rad_s:  Velocidade angular desejada [rad/s].

        Returns:
            WheelSpeeds com percentuais clampeados em [-100, +100].
        """
        half_d = self._track_gauge_mm / 2.0
        v_left  = linear_velocity_mm_s - angular_velocity_rad_s * half_d
        v_right = linear_velocity_mm_s + angular_velocity_rad_s * half_d

        left_pct  = clamp((v_left  / self._max_speed_mm_s) * 100.0, -100.0, 100.0)
        right_pct = clamp((v_right / self._max_speed_mm_s) * 100.0, -100.0, 100.0)

        return WheelSpeeds(left_percent=left_pct, right_percent=right_pct)

    def from_pid_correction(
        self,
        forward_speed_mm_s: float,
        pid_correction: float,
        correction_scale_rad_s: float = 3.14,
    ) -> WheelSpeeds:
        """
        Atalho para integrar saída do PID com velocidade de avanço.

        A correção do PID ([-100, +100]) é mapeada para velocidade angular:
          ω = (pid_correction / 100.0) × correction_scale_rad_s

        Args:
            forward_speed_mm_s:     Velocidade de avanço nominal [mm/s].
            pid_correction:         Saída do PIDController ∈ [-100, +100].
            correction_scale_rad_s: Fator de escala angular [rad/s].
        """
        omega = (pid_correction / 100.0) * correction_scale_rad_s
        return self.compute(forward_speed_mm_s, omega)



# ============================================================================
# ORIGEM: firmware/raspberry_pi_zero/controllers/grabber_controller.py
# ============================================================================
"""
GrabberController — máquina de estados hierárquica da garra robótica.

Fundamentação: sub-FSM aninhada (Harel, 1987)
----------------------------------------------
A garra opera como um estado composto do Harel statechart global:
dentro de ENTER_RESCUE → PICK_VICTIM existe a sub-FSM de captura,
cujos estados internos são invisíveis à máquina de estados de nível
superior (opacidade hierárquica). A máquina externa só enxerga
dois eventos: ``sequence_started`` e ``sequence_completed``.

Sequência de captura (baseada nos parâmetros físicos do README)
----------------------------------------------------------------
  IDLE
   ↓ trigger: start_pick()
  OPENING         → abre garras (claw_left=90°, claw_right=0°)
   ↓ timer: 400 ms
  LOWERING        → desce braço (elevation=0°)
   ↓ timer: 700 ms
  GRASPING        → fecha garras sobre a vítima
   ↓ timer: 500 ms
  ELEVATING       → eleva braço com vítima (elevation=120°)
   ↓ timer: 800 ms
  TRANSPORTING    → move braço horizontal até compartimento (horizontal=90°)
   ↓ timer: 600 ms
  RELEASING       → abre garras para depositar vítima
   ↓ timer: 400 ms
  RETURNING       → retorna à posição idle (horizontal=45°, elevation=0°)
   ↓ timer: 700 ms
  IDLE            → publica SequenceCompletedEvent

Escolha de sequenciamento temporal vs. por sensor
---------------------------------------------------
O sequenciamento por timer (open-loop) foi escolhido em vez de
feedback de posição por encoder de servo porque:
  1. Micro-servos de baixo custo não possuem encoder de posição;
  2. O tempo de movimento é determinístico para carga constante
     (vítimas de massa ≤ 50 g conforme especificação do projeto);
  3. Adicionar sensores de força/posição aumentaria custo e complexidade
     sem ganho significativo dado o controle de tempo de tentativa da OBR.

A técnica é equivalente ao controle por perfil de velocidade trapezoidal
usado em CNC: sem feedback, mas com movimentos calculados para a
cinemática conhecida do sistema (Corke, 2017, §5.2).

Referências:
  Harel, D. (1987). Statecharts: A visual formalism for complex systems.
  Science of Computer Programming, 8(3), 231–274.
  Corke, P. (2017). Robotics, Vision and Control. Springer, 2ª ed.
"""

import threading
import time
from enum import Enum, auto
from typing import Callable, TYPE_CHECKING


class _GrabSeq(Enum):
    """Estados internos da sub-FSM da garra (opacos à FSM superior)."""
    IDLE         = auto()
    OPENING      = auto()
    LOWERING     = auto()
    GRASPING     = auto()
    ELEVATING    = auto()
    TRANSPORTING = auto()
    RELEASING    = auto()
    RETURNING    = auto()


# Posições de servo por estado [graus]
_SERVO_POSITIONS: dict[_GrabSeq, dict[ServoChannel, float]] = {
    _GrabSeq.IDLE: {
        ServoChannel.GRABBER_ELEVATION:  0.0,
        ServoChannel.GRABBER_HORIZONTAL: 45.0,
        ServoChannel.GRABBER_CLAW_LEFT:  0.0,
        ServoChannel.GRABBER_CLAW_RIGHT: 90.0,
    },
    _GrabSeq.OPENING: {
        ServoChannel.GRABBER_CLAW_LEFT:  90.0,
        ServoChannel.GRABBER_CLAW_RIGHT: 0.0,
    },
    _GrabSeq.LOWERING: {
        ServoChannel.GRABBER_ELEVATION: 0.0,
    },
    _GrabSeq.GRASPING: {
        ServoChannel.GRABBER_CLAW_LEFT:  0.0,
        ServoChannel.GRABBER_CLAW_RIGHT: 90.0,
    },
    _GrabSeq.ELEVATING: {
        ServoChannel.GRABBER_ELEVATION: 120.0,
    },
    _GrabSeq.TRANSPORTING: {
        ServoChannel.GRABBER_HORIZONTAL: 90.0,
    },
    _GrabSeq.RELEASING: {
        ServoChannel.GRABBER_CLAW_LEFT:  90.0,
        ServoChannel.GRABBER_CLAW_RIGHT: 0.0,
    },
    _GrabSeq.RETURNING: {
        ServoChannel.GRABBER_HORIZONTAL: 45.0,
        ServoChannel.GRABBER_ELEVATION:   0.0,
        ServoChannel.GRABBER_CLAW_LEFT:   0.0,
        ServoChannel.GRABBER_CLAW_RIGHT: 90.0,
    },
}

# Duração de cada estado em segundos
_STATE_DURATIONS_S: dict[_GrabSeq, float] = {
    _GrabSeq.OPENING:      0.40,
    _GrabSeq.LOWERING:     0.70,
    _GrabSeq.GRASPING:     0.50,
    _GrabSeq.ELEVATING:    0.80,
    _GrabSeq.TRANSPORTING: 0.60,
    _GrabSeq.RELEASING:    0.40,
    _GrabSeq.RETURNING:    0.70,
}

_SEQUENCE: list[_GrabSeq] = [
    _GrabSeq.OPENING, _GrabSeq.LOWERING, _GrabSeq.GRASPING,
    _GrabSeq.ELEVATING, _GrabSeq.TRANSPORTING,
    _GrabSeq.RELEASING, _GrabSeq.RETURNING,
]


class GrabberController:
    """
    Controlador da garra robótica: orquestra a sequência de estados do servo
    em uma thread dedicada para não bloquear o laço de controle (100 Hz).

    Uso:
        grabber = GrabberController(servo_driver, logger)
        grabber.start_pick(victim_type=VictimType.LIVE,
                           on_complete=lambda: state_machine.advance())
        # Não bloqueia — callback é invocado ao final da sequência.
    """

    __slots__ = (
        "_servo", "_logger", "_state",
        "_thread", "_stop_event", "_lock",
    )

    def __init__(
        self,
        servo_driver: "ServoDriver",
        logger: "ILogger",
    ) -> None:
        self._servo = servo_driver
        self._logger = logger
        self._state = _GrabSeq.IDLE
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------

    def start_pick(
        self,
        victim_type: VictimType = VictimType.LIVE,
        on_complete: Callable[[], None] | None = None,
    ) -> None:
        """
        Inicia a sequência de captura assincronamente.

        Args:
            victim_type: Tipo de vítima (determina compartimento de destino).
            on_complete: Callback invocado ao final da sequência, na thread da garra.

        Raises:
            ActuatorException: Se a garra já estiver em execução.
        """
        with self._lock:
            if self._state != _GrabSeq.IDLE:
                raise ActuatorException(
                    "GrabberController: sequência já em andamento",
                    context={"estado_atual": self._state.name},
                )
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run_sequence,
                args=(on_complete,),
                daemon=True,
                name="GrabberSequence",
            )
            self._thread.start()

    def abort(self) -> None:
        """
        Interrompe a sequência e retorna à posição IDLE.
        Seguro para chamar de qualquer thread.
        """
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._execute_state(_GrabSeq.RETURNING)
        with self._lock:
            self._state = _GrabSeq.IDLE
        self._logger.warning("Sequência da garra abortada — retornando à posição inicial")

    @property
    def is_idle(self) -> bool:
        with self._lock:
            return self._state == _GrabSeq.IDLE

    @property
    def current_state(self) -> str:
        with self._lock:
            return self._state.name

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _run_sequence(self, on_complete: Callable[[], None] | None) -> None:
        """Thread da sequência: executa cada estado com sua duração configurada."""
        for state in _SEQUENCE:
            if self._stop_event.is_set():
                break
            with self._lock:
                self._state = state

            self._logger.info(f"Garra → {state.name}")
            self._execute_state(state)

            duration = _STATE_DURATIONS_S.get(state, 0.0)
            if self._stop_event.wait(timeout=duration):
                break  # abortado durante espera

        with self._lock:
            self._state = _GrabSeq.IDLE

        self._logger.info("Sequência da garra concluída")
        if on_complete and not self._stop_event.is_set():
            try:
                on_complete()
            except Exception as exc:
                self._logger.error("Exceção no callback on_complete", erro=str(exc))

    def _execute_state(self, state: _GrabSeq) -> None:
        """Envia comandos de servo para as posições definidas pelo estado."""
        positions = _SERVO_POSITIONS.get(state, {})
        for channel, angle in positions.items():
            try:
                self._servo.execute(ServoCommand(channel=channel, angle_degrees=angle))
            except Exception as exc:
                self._logger.error(
                    f"Falha ao mover servo {channel.name} → {angle}°",
                    erro=str(exc),
                )



# ============================================================================
# ORIGEM: firmware/raspberry_pi_zero/communication/pi5_bridge.py
# ============================================================================
"""
Pi5Bridge — ponte de comunicação bidirecional Pi Zero ↔ Pi5.

Papel arquitetural na separação Pi5 / Pi Zero
----------------------------------------------
O Pi5Bridge é o único ponto de entrada de comandos externos no firmware
do Pi Zero. Todos os dados vindos do Pi5 passam por aqui antes de serem
despachados ao Message Bus local. Todos os dados saindo (telemetria,
estado de sensores, eventos) passam por aqui antes de serem transmitidos.

Esta separação estrita — sem acoplamento direto entre o Decision Engine
(Pi5) e os drivers de motor (Pi Zero) — materializa o padrão Mediator
(Gamma et al., 1994): o Pi5Bridge medeia a comunicação, evitando que
os módulos de percepção/controle do Pi Zero conheçam a existência do Pi5.

Protocolo de comunicação (herda da Fase 1)
-------------------------------------------
O transporte físico é o UARTTransport (produção) ou LoopbackTransport
(testes). Em ambos os casos, a serialização usa MessageSerializer (JSON)
e o enquadramento usa encode_frame / FrameDecoder (HDLC-like, CRC-8).
A Pi5Bridge abstrai completamente o transporte: o ControlLoop só chama
``bridge.send_to_pi5(message)`` e ``bridge.start()``.

Tópicos de despacho
---------------------
Cada comando recebido é publicado em um tópico derivado do CommandType:
  MOVE            → Topics.MOTOR_COMMAND
  SET_PID_GAINS   → Topics.PID_GAINS_UPDATE
  GRABBER_OPEN    → Topics.GRABBER_COMMAND
  STOP_ALL        → Topics.EMERGENCY_STOP
  HEARTBEAT       → Topics.HEARTBEAT

O ControlLoop e o GrabberController subscribem a esses tópicos,
desacoplando receptor (Pi5Bridge) de executores (drivers).

Thread model
-------------
A Pi5Bridge cria uma única thread de recepção (daemon). O envio
(send_to_pi5) é chamado pela thread do ControlLoop de forma síncrona.
thread-safety: MessageSerializer é stateless (thread-safe); o transport
usa lock interno para write(). O barramento usa RLock (Fase 1).

Referência: Gamma, E. et al. (1994). Design Patterns. Addison-Wesley.
"""

import threading
from typing import TYPE_CHECKING


# Mapeamento CommandType → tópico do barramento local
_COMMAND_TOPIC: dict[CommandType, str] = {
    CommandType.MOVE:              Topics.MOTOR_COMMAND,
    CommandType.SET_MOTOR_SPEED:   Topics.MOTOR_COMMAND,
    CommandType.SET_SERVO_ANGLE:   Topics.SERVO_COMMAND,
    CommandType.GRABBER_OPEN:      Topics.GRABBER_COMMAND,
    CommandType.GRABBER_CLOSE:     Topics.GRABBER_COMMAND,
    CommandType.GRABBER_ELEVATE:   Topics.GRABBER_COMMAND,
    CommandType.GRABBER_LOWER:     Topics.GRABBER_COMMAND,
    CommandType.SET_PID_GAINS:     Topics.PID_GAINS_UPDATE,
    CommandType.STOP_ALL:          Topics.EMERGENCY_STOP,
    CommandType.HEARTBEAT:         Topics.HEARTBEAT,
    CommandType.REQUEST_STATUS:    Topics.DIAGNOSTICS,
    CommandType.SENSOR_TELEMETRY:  Topics.SENSOR_TELEMETRY,
}


class Pi5Bridge:
    """
    Camada de transporte bidirecional entre o firmware do Pi Zero e o Pi5.

    Ciclo de vida:
        bridge = Pi5Bridge(transport, bus, logger)
        bridge.start()                  # abre UART, inicia thread de recepção
        bridge.send_to_pi5(msg)         # envio pelo ControlLoop
        bridge.stop()                   # shutdown ordenado
    """

    __slots__ = (
        "_transport", "_bus", "_logger",
        "_serializer", "_running", "_rx_thread",
        "_rx_count", "_tx_count", "_error_count",
    )

    def __init__(
        self,
        transport: "ITransport",
        bus: "IMessageBus",
        logger: "ILogger",
    ) -> None:
        self._transport  = transport
        self._bus        = bus
        self._logger     = logger
        self._serializer = MessageSerializer()
        self._running    = False
        self._rx_thread: threading.Thread | None = None
        self._rx_count   = 0
        self._tx_count   = 0
        self._error_count= 0

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Abre o transporte e inicia a thread de recepção. Idempotente."""
        if self._running:
            return
        self._transport.connect()
        self._running = True
        self._rx_thread = threading.Thread(
            target=self._receive_loop,
            daemon=True,
            name="Pi5Bridge-RX",
        )
        self._rx_thread.start()
        self._logger.info("Pi5Bridge iniciada", transporte=type(self._transport).__name__)

    def stop(self) -> None:
        """Encerra a thread de recepção e fecha o transporte."""
        self._running = False
        if self._rx_thread and self._rx_thread.is_alive():
            self._rx_thread.join(timeout=1.5)
        self._transport.disconnect()
        self._logger.info(
            "Pi5Bridge encerrada",
            mensagens_rx=self._rx_count,
            mensagens_tx=self._tx_count,
            erros=self._error_count,
        )

    # ------------------------------------------------------------------
    # Envio → Pi5
    # ------------------------------------------------------------------

    def send_to_pi5(self, message: Message) -> None:
        """
        Serializa e transmite uma mensagem ao Pi5.

        Thread-safe: pode ser chamado de qualquer thread.

        Args:
            message: Message já construído (origin=PI_ZERO, destination=PI5).
        """
        try:
            payload = self._serializer.serialize(message)
            self._transport.send(payload)
            self._tx_count += 1
        except CommunicationException as exc:
            self._error_count += 1
            self._logger.error(
                "Falha ao enviar mensagem ao Pi5",
                command=message.command.name,
                erro=str(exc),
            )

    # ------------------------------------------------------------------
    # Recepção ← Pi5 (thread dedicada)
    # ------------------------------------------------------------------

    def _receive_loop(self) -> None:
        """
        Loop de recepção: aguarda payload do transport e despacha ao barramento.

        O timeout de 100 ms garante que a thread verifica ``_running``
        a cada 100 ms — latência máxima de shutdown de 100 ms.
        """
        while self._running:
            try:
                raw = self._transport.receive(timeout_ms=100)
                if raw is None:
                    continue
                msg = self._serializer.deserialize(raw)
                self._rx_count += 1
                self._dispatch(msg)
            except CommunicationException as exc:
                self._error_count += 1
                self._logger.warning(
                    "Mensagem recebida do Pi5 inválida ou corrompida",
                    erro=str(exc),
                )
            except Exception as exc:
                self._error_count += 1
                self._logger.error("Erro inesperado na thread de recepção", erro=str(exc))

    def _dispatch(self, msg: Message) -> None:
        """
        Publica a mensagem no tópico correspondente ao CommandType.

        Comandos desconhecidos são descartados com aviso — extensibilidade
        sem quebra de compatibilidade: o Pi5 pode enviar comandos de versão
        futura sem crashar o firmware do Pi Zero.
        """
        topic = _COMMAND_TOPIC.get(msg.command)
        if topic is None:
            self._logger.warning(
                "Comando desconhecido recebido do Pi5 — descartado",
                command=msg.command.name,
            )
            return
        self._logger.debug(
            "Comando despachado ao barramento",
            command=msg.command.name,
            topic=topic,
        )
        self._bus.publish(topic, msg)

    # ------------------------------------------------------------------
    # Propriedades de diagnóstico
    # ------------------------------------------------------------------

    @property
    def rx_count(self) -> int:
        return self._rx_count

    @property
    def tx_count(self) -> int:
        return self._tx_count

    @property
    def error_count(self) -> int:
        return self._error_count

    @property
    def is_running(self) -> bool:
        return self._running



# ============================================================================
# ORIGEM: firmware/raspberry_pi_zero/services/motor_stop_service.py
# ============================================================================
"""
MotorStopService — handler de estado seguro para parada de emergência física.

Posição na cadeia de segurança (complemento da Fase 2)
---------------------------------------------------------
A Fase 2 definiu:
  ISafeStateHandler → interface
  LoggingSafeStateHandler → registra no log
  CallableHandler → chama função arbitrária

Este módulo fornece o handler concreto de mais alta prioridade para o
firmware do Pi Zero: parada imediata das esteiras e desativação dos
servos. É o primeiro handler a ser registrado no Watchdog do Pi Zero,
antes de LoggingSafeStateHandler — garantindo que os motores param antes
de qualquer outra ação, inclusive de logging (que poderia falhar por
I/O, sem impactar a parada dos motores).

Princípio de fail-safe (Laprie, 1992)
----------------------------------------
Em sistemas embarcados de robótica autônoma, a parada mecânica é o
estado mais seguro possível. Mesmo que todos os outros módulos falhem,
se os motores pararem, o risco físico é eliminado. Por isso este handler
é SEMPRE o primeiro a executar, NUNCA é removido do Watchdog, e NÃO
depende de nenhum outro subsistema (logging, bus, etc.) para operar.

Referência: Laprie, J.C. (1992). Dependability: Basic Concepts and
Terminology. Springer. (ver também IEC 61508 — Functional Safety)
"""

from typing import TYPE_CHECKING


class MotorStopService(ISafeStateHandler):
    """
    Para motores e servos imediatamente ao receber uma chamada de emergência.

    Implementa ISafeStateHandler (Fase 2) para integração direta com o
    Watchdog. Deve ser registrado como o PRIMEIRO handler:

        watchdog.register_handler(MotorStopService(motors, servos))
        watchdog.register_handler(LoggingSafeStateHandler(logger))
        watchdog.arm()
    """

    __slots__ = ("_motors", "_servos")

    def __init__(
        self,
        motor_driver: "MotorDriver",
        servo_driver: "ServoDriver",
    ) -> None:
        self._motors = motor_driver
        self._servos = servo_driver

    def handle(self, reason: str) -> None:
        """
        Para ambas as esteiras e desativa PWM de todos os servos.

        Intencionalmente SEM logging: logging pode falhar (disco cheio,
        I/O error) e não deve bloquear a parada física dos motores.
        """
        try:
            self._motors.stop()
        except Exception:
            pass  # Melhor esforço — nunca lançar exceção em handler de emergência

        try:
            self._servos.stop()
        except Exception:
            pass



# ============================================================================
# ORIGEM: firmware/raspberry_pi_zero/core/control_loop.py
# ============================================================================
"""
ControlLoop — laço de controle determinístico do firmware reativo.

Arquitetura do laço: Sense → Compute → Act (SCA)
--------------------------------------------------
O laço de controle implementa o paradigma clássico de robótica reativa
(Brooks, 1986 — Subsumption Architecture), materializado no ciclo:

  Sense:   Leitura de sensores (QTR-8A, HuskyLens, VL53L0X, TCS34725)
  Compute: Fusão sensorial + PID + cinemática diferencial
  Act:     Comandar atuadores (motores, servos)

A taxa nominal é 100 Hz (período de 10 ms). Em Linux sem RT-patch, o
jitter típico é ±1–3 ms; o controlador mede o Δt real a cada ciclo e
o injeta no PID para compensar variações de tempo (Δt variável, §5.4
de Åström & Wittenmark, 1997).

Organização temporal do ciclo (10 ms total disponível)
--------------------------------------------------------
  [0–1 ms]  Leitura QTR-8A via SPI (8 canais × MCP3008)
  [1–2 ms]  Leitura HuskyLens via I²C (apenas se dado novo disponível)
  [2–3 ms]  Leitura VL53L0X (somente a cada 5 ciclos = 20 Hz)
  [3–4 ms]  Leitura TCS34725 (somente a cada 10 ciclos = 10 Hz)
  [4–5 ms]  Fusão sensorial + PID (puro cálculo, < 0.1 ms em ARM Cortex-A53)
  [5–6 ms]  Cinemática diferencial + escrita GPIO PWM
  [6–10 ms] Sleep até próximo período (precision sleep via perf_counter)

Subsensores com taxa reduzida (cycle-skipping)
-----------------------------------------------
VL53L0X e TCS34725 têm latência de integração ≥ 24 ms, incompatível com
100 Hz. A solução é cycle-skipping: ler esses sensores apenas a cada N
ciclos, mantendo o resultado anterior para os ciclos intermediários.
Esta técnica é equivalente ao sub-sampling em DSP e é amplamente usada
em sistemas embarcados de tempo real (Buttazzo, 2011, §7.3).

Tratamento de falha de sensor
-------------------------------
Se um sensor falha durante a missão (is_healthy() = False), o ControlLoop:
  1. Registra o evento no logger
  2. Publica no barramento (Topics.SYSTEM_ERROR)
  3. Continua operando com os sensores restantes (degradação graciosa)
  4. O Decision Engine (Pi5) pode decidir abortar com base nesse evento

Referências:
  Brooks, R.A. (1986). A robust layered control system for a mobile robot.
  IEEE J. Robotics and Automation, 2(1), 14–23.
  Buttazzo, G.C. (2011). Hard Real-Time Computing Systems. Springer, 3ª ed.
"""

import threading
import time
from dataclasses import dataclass, field
from typing import Any, TYPE_CHECKING



# Cycle-skipping: VL53L0X a 20 Hz (a cada 5 ciclos de 100 Hz)
_VL53L0X_SKIP  = 5
# Cycle-skipping: TCS34725 a 10 Hz (a cada 10 ciclos)
_TCS34725_SKIP = 10
# Velocidade padrão de seguimento de linha (mm/s)
_DEFAULT_FORWARD_SPEED_MM_S = 250.0


@dataclass(slots=True)
class ControlLoopStats:
    """Estatísticas acumuladas de desempenho do laço de controle."""
    cycles: int = 0
    dt_min_ms: float = 9999.0
    dt_max_ms: float = 0.0
    dt_sum_ms: float = 0.0
    line_lost_count: int = 0
    obstacle_count: int = 0

    @property
    def dt_avg_ms(self) -> float:
        return self.dt_sum_ms / self.cycles if self.cycles else 0.0


class ControlLoop:
    """
    Laço de controle reativo do Pi Zero: lê sensores, computa PID e
    aciona motores a ~100 Hz com compensação de jitter de scheduler.
    """

    __slots__ = (
        "_qtr8a", "_huskylens", "_vl53l0x", "_tcs34725",
        "_pid", "_estimator", "_motors", "_differential",
        "_bus", "_telemetry", "_logger",
        "_target_period_s", "_forward_speed_mm_s",
        "_stop_event", "_thread",
        "_cycle", "_stats",
        "_last_distance_mm", "_last_color_marker",
        "_pi5_bridge", "_wheel_speeds_left", "_wheel_speeds_right",
    )

    def __init__(
        self,
        qtr8a:        "QTR8ADriver",
        huskylens:    "HuskyLensDriver",
        vl53l0x:      "VL53L0XDriver",
        tcs34725:     "TCS34725Driver",
        pid:          "PIDController",
        estimator:    "LinePositionEstimator",
        motors:       "MotorDriver",
        differential: "DifferentialController",
        bus:          "IMessageBus",
        telemetry:    "TelemetryRecorder",
        logger:       "ILogger",
        target_hz:    float = 100.0,
        forward_speed_mm_s: float = _DEFAULT_FORWARD_SPEED_MM_S,
        pi5_bridge: Any = None,
    ) -> None:
        self._qtr8a       = qtr8a
        self._huskylens   = huskylens
        self._vl53l0x     = vl53l0x
        self._tcs34725    = tcs34725
        self._pid         = pid
        self._estimator   = estimator
        self._motors      = motors
        self._differential = differential
        self._bus         = bus
        self._telemetry   = telemetry
        self._logger      = logger
        self._target_period_s = 1.0 / target_hz
        self._forward_speed_mm_s = forward_speed_mm_s
        self._stop_event  = threading.Event()
        self._thread: threading.Thread | None = None
        self._cycle = 0
        self._stats = ControlLoopStats()
        self._last_distance_mm: float = 9999.0
        self._last_color_marker: Any = None
        self._pi5_bridge = pi5_bridge   # Fase 9: opcional — se None, telemetria não é encaminhada ao Pi5
        self._wheel_speeds_left: float = 0.0
        self._wheel_speeds_right: float = 0.0

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Inicia o laço em thread dedicada. Idempotente."""
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run,
            daemon=True,
            name="ControlLoop-100Hz",
        )
        self._thread.start()
        self._logger.info("ControlLoop iniciado", target_hz=round(1.0 / self._target_period_s))

    def stop(self) -> None:
        """Para o laço e aguarda encerramento da thread."""
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=0.5)
            self._thread = None
        self._motors.stop()
        self._logger.info(
            "ControlLoop encerrado",
            ciclos=self._stats.cycles,
            dt_avg_ms=round(self._stats.dt_avg_ms, 2),
            dt_max_ms=round(self._stats.dt_max_ms, 2),
        )

    def set_forward_speed(self, speed_mm_s: float) -> None:
        """Ajusta a velocidade de avanço nominal em tempo de execução."""
        self._forward_speed_mm_s = clamp(speed_mm_s, 0.0, 450.0)

    @property
    def stats(self) -> ControlLoopStats:
        return self._stats

    # ------------------------------------------------------------------
    # Laço principal
    # ------------------------------------------------------------------

    def _run(self) -> None:
        """Thread principal: timing preciso via perf_counter."""
        t_last = time.perf_counter()
        while not self._stop_event.is_set():
            t_now = time.perf_counter()
            dt_s  = clamp(t_now - t_last, _DT_MIN_S, _DT_MAX_S)
            t_last = t_now

            self._execute_cycle(dt_s)

            # Dorme pelo tempo restante do período
            elapsed = time.perf_counter() - t_now
            sleep_s = self._target_period_s - elapsed
            if sleep_s > 0:
                time.sleep(sleep_s)

    def _execute_cycle(self, dt_s: float) -> None:
        """
        Executa um ciclo completo Sense → Compute → Act e registra telemetria.
        """
        self._cycle += 1

        # --- SENSE -------------------------------------------------------
        qtr_pos, hl_pos = self._sense_line()
        if self._cycle % _VL53L0X_SKIP  == 0: self._sense_distance()
        if self._cycle % _TCS34725_SKIP == 0: self._sense_color()

        # --- COMPUTE -----------------------------------------------------
        estimate = self._estimator.estimate(qtr_pos, hl_pos)

        if estimate.position is None:
            # Linha perdida: para motores e publica evento
            self._motors.stop()
            self._pid.reset()
            if self._cycle % 10 == 0:   # throttle: 1 evento a cada 100 ms
                self._bus.publish(Topics.LINE_LOST,
                                  LineLostEvent(source="control_loop"))
            self._stats.line_lost_count += 1
        else:
            correction = self._pid.compute(0.0, estimate.position, dt_s)
            speeds = self._differential.from_pid_correction(
                self._forward_speed_mm_s, correction,
            )
            self._wheel_speeds_left  = speeds.left_percent
            self._wheel_speeds_right = speeds.right_percent

            # --- ACT -----------------------------------------------------
            self._motors.execute(MotorSpeedCommand(MotorChannel.LEFT,  speeds.left_percent))
            self._motors.execute(MotorSpeedCommand(MotorChannel.RIGHT, speeds.right_percent))

        # --- TELEMETRIA --------------------------------------------------
        self._publish_telemetry(estimate, dt_s)
        self._forward_telemetry_to_pi5(estimate)
        self._update_stats(dt_s)

    # ------------------------------------------------------------------
    # Sense helpers
    # ------------------------------------------------------------------

    def _sense_line(self) -> tuple[float | None, float | None]:
        """Lê QTR-8A e HuskyLens; retorna posições individuais."""
        qtr_pos = None
        try:
            qtr_pos = self._qtr8a.estimate_line_position()
        except Exception as exc:
            self._logger.warning("Falha na leitura QTR-8A", erro=str(exc))

        hl_pos = None
        try:
            blocks = self._huskylens.read()
            if blocks:
                # Normaliza x_center (0–320) para [-1, +1]
                hl_pos = (blocks[0].x_center / 160.0) - 1.0
        except Exception as exc:
            self._logger.warning("Falha na leitura HuskyLens", erro=str(exc))

        return qtr_pos, hl_pos

    def _sense_distance(self) -> None:
        try:
            reading = self._vl53l0x.read()
            if reading.is_valid:
                self._last_distance_mm = reading.distance_mm
                if reading.distance_mm < 80.0:
                    self._bus.publish(
                        Topics.OBSTACLE_DETECTED,
                        ObstacleDetectedEvent(source="vl53l0x",
                                              distance_mm=reading.distance_mm),
                    )
        except Exception:
            pass

    def _sense_color(self) -> None:
        try:
            reading = self._tcs34725.read()
            marker  = self._tcs34725.classify(reading)
            if marker != LineColorMarker.NONE:
                self._bus.publish(
                    Topics.COLOR_MARKER_DETECTED,
                    ColorMarkerDetectedEvent(source="tcs34725", marker=marker),
                )
        except Exception:
            pass

    def _publish_telemetry(self, estimate: Any, dt_s: float) -> None:
        if self._cycle % 5 != 0:   # telemetria a 20 Hz
            return
        try:
            if estimate.position is not None:
                self._telemetry.record("pid", "line_position",   estimate.position)
                self._telemetry.record("pid", "confidence",      estimate.confidence)
            self._telemetry.record("control", "dt_ms",           dt_s * 1000.0, unit="ms")
            self._telemetry.record("sensors", "distance_mm",     self._last_distance_mm, unit="mm")
        except Exception:
            pass

    def _forward_telemetry_to_pi5(self, estimate: Any) -> None:
        """
        Encaminha os dados de percepção do ciclo ao Pi5 via CommandType.SENSOR_TELEMETRY.

        Throttle a 20 Hz (mesmo período do _publish_telemetry local): a camada
        deliberativa do Pi5 opera a DECISION_LOOP_FREQUENCY_HZ (Fase 0, ~20 Hz),
        de modo que encaminhar a 100 Hz seria desperdício de banda UART sem
        ganho de informação para o consumidor.

        Gap de protocolo fechado nesta revisão: antes desta alteração, o
        Pi Zero registrava telemetria apenas localmente (TelemetryRecorder),
        sem nenhum mecanismo de encaminhamento ao Pi5 — o DecisionEngine
        (Fase 8) não tinha como receber leituras reais de sensor pela rede.
        """
        if self._pi5_bridge is None or self._cycle % 5 != 0:
            return
        try:
            from dataclasses import asdict

            marker_name = (
                self._last_color_marker.name.lower()
                if self._last_color_marker is not None else "none"
            )
            msg = Message(
                origin=MessageOrigin.PI_ZERO,
                destination=MessageOrigin.PI5,
                command=CommandType.SENSOR_TELEMETRY,
                priority=MessagePriority.NORMAL,
                payload={
                    "qtr8a_position":     estimate.qtr8a_position,
                    "huskylens_position": estimate.huskylens_position,
                    "distance_mm":        self._last_distance_mm,
                    "color_marker":       marker_name,
                    "wheel_left_mm_s":    self._wheel_speeds_left  * (self._forward_speed_mm_s / 100.0),
                    "wheel_right_mm_s":   self._wheel_speeds_right * (self._forward_speed_mm_s / 100.0),
                },
            )
            self._pi5_bridge.send_to_pi5(msg)
        except Exception as exc:
            self._logger.warning("Falha ao encaminhar telemetria ao Pi5", erro=str(exc))

    def _update_stats(self, dt_s: float) -> None:
        dt_ms = dt_s * 1000.0
        s = self._stats
        s.cycles += 1
        s.dt_sum_ms += dt_ms
        if dt_ms < s.dt_min_ms: s.dt_min_ms = dt_ms
        if dt_ms > s.dt_max_ms: s.dt_max_ms = dt_ms



# ============================================================================
# ORIGEM: firmware/raspberry_pi_zero/core/reactive_node.py
# ============================================================================
"""
ReactiveNode — orquestrador da camada reativa do Pi Zero.

Nível de abstração
-------------------
O ReactiveNode é o componente de mais alto nível do firmware do Pi Zero.
Ele combina todos os subsistemas (drivers, PID, atuadores, comunicação,
watchdog) em uma unidade coesa, responsável pelo ciclo de vida completo
da camada reativa:

  1. Inicialização dos drivers e do barramento local
  2. Registro de handlers no Watchdog (MotorStopService primeiro)
  3. Início da comunicação com o Pi5 (Pi5Bridge)
  4. Execução do SelfTest (Fase 2 — diagnostics)
  5. Início do ControlLoop
  6. Shutdown ordenado

Relação com a arquitetura de três camadas (Gat, 1998)
------------------------------------------------------
O ReactiveNode implementa a camada reativa inteira do modelo de três
camadas. Segundo Gat, a camada reativa deve:
  - Responder a estímulos em tempo determinístico (aqui: ≤ 10 ms via ControlLoop)
  - Não realizar raciocínio simbólico ou planejamento (delegado ao Pi5)
  - Executar comandos da camada executiva sem questionar (Pi5 → Pi5Bridge → bus)

O ReactiveNode materializa exatamente este contrato: recebe comandos,
executa-os imediatamente e reporta estado de volta ao Pi5.

Referência: Gat, E. (1998). On three-layer architectures. Artificial
Intelligence and Mobile Robots. AAAI Press, pp. 195–210.
"""

import yaml
from pathlib import Path
from typing import TYPE_CHECKING



class ReactiveNode:
    """
    Orquestrador do firmware reativo do Pi Zero.

    Construído via ``ReactiveNode.from_config(config_dir)`` para produção
    ou instanciado diretamente com componentes injetados para testes.
    """

    def __init__(
        self,
        control_loop: "ControlLoop",
        bridge: "Pi5Bridge",
        watchdog: Watchdog,
        heartbeat_monitor: HeartbeatMonitor,
        log_manager: LogManager,
    ) -> None:
        self._control_loop = control_loop
        self._bridge       = bridge
        self._watchdog     = watchdog
        self._hb_monitor   = heartbeat_monitor
        self._log_manager  = log_manager
        self._logger = log_manager.get_logger("reactive_node")

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Inicia todos os subsistemas na ordem correta."""
        self._logger.info("ReactiveNode iniciando", componentes=[
            "watchdog", "heartbeat_monitor", "pi5_bridge", "control_loop",
        ])
        self._watchdog.arm()
        self._hb_monitor.start()
        self._bridge.start()
        self._control_loop.start()
        self._logger.info("ReactiveNode ativo — aguardando comandos do Pi5")

    def stop(self) -> None:
        """Encerra todos os subsistemas na ordem inversa (LIFO)."""
        self._logger.info("ReactiveNode encerrando")
        self._control_loop.stop()
        self._bridge.stop()
        self._hb_monitor.stop()
        self._watchdog.disarm()
        self._log_manager.close_all()



# ============================================================================
# ORIGEM: firmware/raspberry_pi_zero/main.py
# ============================================================================
"""
main.py — entry point do firmware reativo do Raspberry Pi Zero 2W.

Fluxo de BOOT (conforme "Máquina de Estados" do projeto)
----------------------------------------------------------
  BOOT → INITIALIZATION → SELF_TEST → CALIBRATION →
  WAIT_START_BUTTON → [missão em curso] → STOP

Em produção (Pi Zero real), este script é iniciado como serviço systemd
no boot do sistema operacional. A sequência de inicialização é:
  1. Configurar logger e barramento local
  2. Armar Watchdog com MotorStopService (primeiro) + LoggingSafeStateHandler
  3. Iniciar Pi5Bridge (recepção de heartbeat + comandos)
  4. Executar SelfTest — 5 verificações de software
  5. Calibrar sensores (QTR-8A + TCS34725) via comando do Pi5
  6. Aguardar sinal de START do Pi5
  7. Iniciar ControlLoop (100 Hz)
  8. Entrar em loop de manutenção (health check periódico)

Modo de uso:
  python3 firmware/raspberry_pi_zero/main.py [--config PATH] [--mock]

  --config PATH  : caminho para o diretório config/ (default: ./config)
  --mock         : usa MockGPIO e LoopbackTransport (para bancada sem hardware)

Tratamento de KeyboardInterrupt / SIGTERM
------------------------------------------
O shutdown é ordenado: ControlLoop para primeiro (motores em zero),
depois Pi5Bridge fecha o UART, depois Watchdog é desarmado.
O handler de SIGTERM invoca o mesmo código de shutdown do KI.
"""

import argparse
import signal
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Firmware reativo — Raspberry Pi Zero 2W")
    parser.add_argument("--config", default=str(ROOT / "config"),
                        help="Diretório de configuração YAML")
    parser.add_argument("--mock",   action="store_true",
                        help="Usa hardware virtual (bancada sem Pi Zero real)")
    return parser.parse_args()


def main(config_dir: Path, use_mock: bool = False, max_idle_cycles: int | None = None) -> int:
    """
    Ponto de entrada principal.

    Args:
        config_dir:      Diretório de configuração YAML.
        use_mock:         Usa MockGPIO e LoopbackTransport (bancada sem hardware).
        max_idle_cycles:  Se fornecido, encerra após N iterações do laço de
                          idle (5s cada) — usado exclusivamente por testes
                          de integração. None (default) preserva o
                          comportamento de produção (roda indefinidamente).

    Returns:
        Código de saída (0 = normal, 1 = erro de inicialização).
    """
    # ---------------------------------------------------------------
    # 1. Infraestrutura de Fase 0-2
    # ---------------------------------------------------------------

    log_config = config_dir / "logging.yaml"
    if log_config.exists():
        log_manager = LogManager.from_config(log_config)
    else:
        log_manager = LogManager.with_defaults(log_dir=str(ROOT / "logs"), level="DEBUG")

    logger    = log_manager.get_logger("main")
    bus       = InMemoryMessageBus()
    telemetry = TelemetryRecorder(bus=bus, logger=log_manager.get_logger("telemetry"))

    logger.info("═" * 55)
    logger.info("OBR Rescue Robot 2026 — Firmware Pi Zero 2W")
    logger.info("═" * 55)

    # ---------------------------------------------------------------
    # 2. Watchdog + MotorStopService
    # ---------------------------------------------------------------

    gpio = MockGPIO() if use_mock else None

    import yaml
    with (config_dir / "motors.yaml").open() as fh:
        motors_cfg = yaml.safe_load(fh)
    with (config_dir / "servos.yaml").open() as fh:
        servos_cfg = yaml.safe_load(fh)

    motors = MotorDriver(
        left_pwm_pin=motors_cfg["left_track"]["pwm_pin"],
        left_dir_pin=motors_cfg["left_track"]["direction_pin"],
        right_pwm_pin=motors_cfg["right_track"]["pwm_pin"],
        right_dir_pin=motors_cfg["right_track"]["direction_pin"],
        gpio_module=gpio,
    )
    servos = ServoDriver(
        channels={
            ServoChannel.GRABBER_ELEVATION:  servos_cfg["elevation"]["pin"],
            ServoChannel.GRABBER_HORIZONTAL: servos_cfg["horizontal"]["pin"],
            ServoChannel.GRABBER_CLAW_LEFT:  servos_cfg["claw_left"]["pin"],
            ServoChannel.GRABBER_CLAW_RIGHT: servos_cfg["claw_right"]["pin"],
        },
        angle_limits={
            ServoChannel.GRABBER_ELEVATION:  (0.0, 120.0),
            ServoChannel.GRABBER_HORIZONTAL: (0.0, 90.0),
            ServoChannel.GRABBER_CLAW_LEFT:  (0.0, 90.0),
            ServoChannel.GRABBER_CLAW_RIGHT: (0.0, 90.0),
        },
        gpio_module=gpio,
    )

    watchdog = Watchdog(bus=bus, logger=log_manager.get_logger("watchdog"))
    watchdog.register_handler(MotorStopService(motors, servos))
    watchdog.register_handler(LoggingSafeStateHandler(logger))
    watchdog.arm()

    # ---------------------------------------------------------------
    # 3. Pi5Bridge
    # ---------------------------------------------------------------

    if use_mock:
        transport = LoopbackTransport()
    else:
        transport = UARTTransport(port=UART_PORT_PI_ZERO, baud_rate=UART_BAUD_RATE)

    bridge = Pi5Bridge(transport=transport, bus=bus,
                       logger=log_manager.get_logger("pi5_bridge"))
    bridge.start()

    hb_monitor = HeartbeatMonitor(bus=bus, timeout_ms=500)
    hb_monitor.start()

    # send_fn=bridge.send_to_pi5 garante que o heartbeat atravesse o UART
    # em vez de ser publicado apenas no barramento local (ver correção em
    # communication/heartbeat/heartbeat_emitter.py) — sem isso, o Pi5 nunca
    # recebe sinal de vida do Pi Zero e seu próprio watchdog dispararia
    # EMERGENCY_STOP indevidamente após o primeiro timeout.
    hb_emitter = HeartbeatEmitter(
        bus=bus, origin=MessageOrigin.PI_ZERO, interval_ms=100,
        send_fn=bridge.send_to_pi5,
    )
    hb_emitter.start()

    # ---------------------------------------------------------------
    # 4. SelfTest
    # ---------------------------------------------------------------
    self_test = SelfTest(bus=bus, logger=log_manager.get_logger("self_test"))
    self_test.register_many(
        MessageBusHealthCheck(bus),
        FilesystemHealthCheck(ROOT / "logs"),
        CommunicationLoopbackHealthCheck(),
        TimingHealthCheck(),
    )
    report = self_test.run_all(check_timeout_ms=3000)
    reporter = DiagnosticsReporter(logger)
    reporter.log_report(report)
    logger.info(report.to_text_summary())

    if not report.all_passed:
        logger.critical("SelfTest falhou — entrando em EMERGENCY_STOP")
        watchdog.trigger("SelfTest reprovado — firmware abortado")
        return 1

    # ---------------------------------------------------------------
    # 5. Drivers de sensor
    # ---------------------------------------------------------------

    with (config_dir / "sensors.yaml").open() as fh:
        sensors_cfg = yaml.safe_load(fh)
    with (config_dir / "pid.yaml").open() as fh:
        pid_cfg = yaml.safe_load(fh)["line_following"]
    with (config_dir / "robot.yaml").open() as fh:
        robot_cfg = yaml.safe_load(fh)

    if use_mock:
        # Stubs mínimos para bancada — substitua por drivers reais no Pi Zero
        class _StubI2C:
            def connect(self): pass
            def disconnect(self): pass
            is_connected = True
            def send(self, d): pass
            def read_register(self, r, n): return bytes(n)
            def receive(self, **kw): return None

        class _StubSPI:
            def open(self): pass
            def close(self): pass
            is_open = True
            def transfer(self, d): return [0, 0, 0]

        hl_transport  = _StubI2C()
        qtr_spi       = _StubSPI()
        vl_transport  = _StubI2C()
        tcs_transport = _StubI2C()
    else:
        hl_transport  = I2CTransport(bus_number=1, device_address=sensors_cfg["tcs34725"]["i2c_address"] if False else 0x32)
        qtr_spi       = SPITransport(bus=0, device=0, max_speed_hz=1_000_000)
        vl_transport  = I2CTransport(bus_number=1, device_address=sensors_cfg["vl53l0x"]["i2c_address"])
        tcs_transport = I2CTransport(bus_number=3, device_address=sensors_cfg["tcs34725"]["i2c_address"])

    huskylens = HuskyLensDriver(hl_transport)
    qtr8a     = QTR8ADriver(qtr_spi)
    vl53l0x   = VL53L0XDriver(vl_transport,
                               obstacle_threshold_mm=sensors_cfg["vl53l0x"]["obstacle_threshold_mm"])
    tcs34725  = TCS34725Driver(tcs_transport,
                                integration_time_ms=sensors_cfg["tcs34725"]["integration_time_ms"],
                                gain=sensors_cfg["tcs34725"]["gain"])

    pid = PIDController(
        kp=pid_cfg["kp"], ki=pid_cfg["ki"], kd=pid_cfg["kd"],
        output_limits=tuple(pid_cfg["output_limits"]),
        dead_band=pid_cfg.get("deadband", 0.02),
    )
    estimator = LinePositionEstimator()
    differential = DifferentialController(
        track_gauge_mm=robot_cfg["geometry"]["track_gauge_mm"],
        max_speed_mm_s=robot_cfg["kinematics"]["max_linear_speed_mm_s"],
    )

    # ---------------------------------------------------------------
    # 6. ControlLoop + shutdown
    # ---------------------------------------------------------------

    loop = ControlLoop(
        qtr8a=qtr8a, huskylens=huskylens, vl53l0x=vl53l0x, tcs34725=tcs34725,
        pid=pid, estimator=estimator, motors=motors, differential=differential,
        bus=bus, telemetry=telemetry, logger=log_manager.get_logger("control_loop"),
        pi5_bridge=bridge,
    )

    def _shutdown(*_):
        logger.info("Sinal de shutdown recebido — encerrando")
        loop.stop()
        bridge.stop()
        hb_emitter.stop()
        hb_monitor.stop()
        watchdog.disarm()
        log_manager.close_all()
        sys.exit(0)

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT,  _shutdown)

    if not use_mock:
        loop.start()

    logger.info("Firmware Pi Zero pronto — aguardando START do Pi5")
    idle_count = 0
    try:
        while True:
            time.sleep(0.05 if max_idle_cycles is not None else 5.0)
            idle_count += 1
            if max_idle_cycles is not None and idle_count >= max_idle_cycles:
                logger.info("max_idle_cycles atingido — encerrando (modo teste)")
                _shutdown()
                break
    except KeyboardInterrupt:
        _shutdown()

    return 0


if __name__ == "__main__":
    args = _parse_args()
    sys.exit(main(Path(args.config), use_mock=args.mock))

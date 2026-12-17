# JOCASTA: agente de IA para troubleshooting de redes (EVE-NG)

Proyecto final de SDN. JOCASTA es un agente basado en Claude que recibe un **síntoma** ("VPC5 no consigue llegar a VPC6"), consulta los routers con herramientas de solo lectura, diagnostica la causa y **propone** una corrección. Ningún cambio se aplica sin aprobación humana, y todo cambio se respalda, se verifica y se puede revertir.

> Principio de diseño: el modelo solo propone; el código decide. Toda salida del modelo se trata como entrada no confiable y se valida en código.

## Arquitectura

```
  Usuario ──► login + frase maestra ──► consola (agent.py) ──► API de Claude
                                              │
                  ┌───────────────────────────┤
                  │                           │
        consultar_router               proponer_cambio
                  │                           │
   tools.py ► SSH (Netmiko) ► R1..R4     policy.py (lista blanca)
   (lista fija de consultas,                  │
    salida filtrada por redact.py)      aprobación humana
                                              │
                                              ▼
                             flow.py: respaldo ► aplicar ► verificar ► guardar | revertir
```

- **Southbound:** SSH con Netmiko (`cisco_ios`).
- **Northbound:** CLI (consola interactiva con `rich`).
- **Control de red:** OSPF (proceso 1, área 0) en los cuatro routers.

## Topología y direccionamiento

Cuatro routers Cisco IOL en EVE-NG, dos hosts VPC y un servidor Ubuntu ("alfa") que aloja el agente.

| Enlace | Red |
|---|---|
| R1 e0/1 ↔ R2 | 10.0.12.0/30 |
| R1 e0/2 ↔ R3 | 10.0.13.0/30 |
| R2 e0/2 ↔ R4 e0/2 | 10.0.24.0/30 |
| R3 e0/1 ↔ R4 e0/1 | 10.0.34.0/30 |
| VPC5 ↔ R1 e0/3 | 192.168.10.0/24 (gateway R1 = .1, VPC5 = .10) |
| VPC6 ↔ R4 e0/3 | 192.168.40.0/24 (gateway R4 = .1, VPC6 = .10) |

Gestión (Ethernet0/0, fuera de OSPF), red 192.168.50.0/24 sobre una red host-only (VMnet1):

| Equipo | IP |
|---|---|
| Servidor del agente | 192.168.50.10 |
| R1 / R2 / R3 / R4 | 192.168.50.11 / .22 / .33 / .44 |

Hay dos caminos de igual costo (ECMP) entre R1 y R4: por R2 y por R3.

## Requisitos

- Ubuntu con Python 3.12 (`python3.12-venv`).
- EVE-NG con la topología anterior. El nodo "Net" debe ser **Cloud1** (`pnet1`), ligado a la segunda tarjeta de red de la VM de EVE-NG en VMnet1. Reinicia los routers tras cambiarlo.
- El servidor tiene una interfaz en 192.168.50.10/24 sin gateway (netplan).
- Una API key de Anthropic (Console, créditos prepagados). No va en el repo.

## Instalación

```bash
git clone git@github.com:joaquinlemus/sdn-last_dance.git
cd sdn-last_dance
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

`paramiko` queda fijado en `4.0.0` a propósito: IOL solo ofrece intercambio de claves `diffie-hellman-group14-sha1`, que las versiones nuevas de Paramiko ya no incluyen.

### Configuración de los routers

En cada router (cambia el hostname y la IP de gestión), con una contraseña tuya en lugar de `<CONTRASEÑA>`:

```
hostname R1
ip domain-name SDN.last-dance
username jocasta privilege 15 secret <CONTRASEÑA>
crypto key generate rsa modulus 2048
ip ssh version 2
interface Ethernet0/0
 ip address 192.168.50.11 255.255.255.0
 no shutdown
line vty 0 4
 login local
 transport input ssh
```

Con la red ya sana, guarda en **cada** router un punto de referencia: `copy running-config unix:baseline.cfg`. Es el estado "bueno conocido" que ofrece `/restaurar` como opción 0.

### Bóveda de secretos y usuarios

```bash
python create_vault.py     # pide la clave de los routers, la API key y una frase maestra (≥ 12 caracteres)
python create_user.py      # crea un usuario de la plataforma (repetir por persona, contraseña ≥ 10 caracteres)
echo 'MODELO=claude-haiku-5-5' > .env    # opcional; modelo inicial (por defecto claude-haiku-5-5)
```

Las claves se guardan cifradas en `vault.enc` (Fernet con clave derivada por scrypt de la frase maestra). El `.env` no contiene secretos.

## Uso

```bash
python agent.py
```

Pide usuario y contraseña de la plataforma (3 intentos) y la frase maestra, y deja una consola abierta. Escribe un síntoma en texto libre y el agente:

1. Consulta los routers y muestra su razonamiento y cada consulta.
2. Si encuentra una falla demostrada, propone un cambio con comprobaciones; el sistema lo valida y lo muestra.
3. Una persona aprueba o rechaza. Si aprueba: respaldo, aplicación, verificación y guardado; si algo falla, se revierte solo.

Cada consulta es independiente: el agente parte del estado real de la red, sin arrastrar datos de consultas anteriores.

También se puede arrancar con un primer síntoma: `python agent.py "VPC5 no consigue llegar a VPC6"`.

### Comandos de la consola

| Comando | Qué hace |
|---|---|
| `/estado` | Vecinos OSPF de los cuatro routers (comprobación directa, sin IA). |
| `/demo [R1-R4]` | Aplica a propósito un cambio dañino (`shutdown` de un enlace OSPF) con aprobación, y muestra la reversión automática. |
| `/restaurar [R1-R4]` | Restaura un router desde un respaldo o desde el baseline (opción 0), con aprobación. Antes guarda el estado actual para poder volver atrás. |
| `/probar` | Prueba comandos escritos a mano contra la política; si la permite y se aprueba, los aplica con el mismo flujo. |
| `/modelo [haiku\|sonnet]` | Muestra o cambia el modelo de IA (lista cerrada de modelos permitidos). |
| `/ayuda`, `/salir` | Ayuda y cierre de sesión. |

## Seguridad

| Requisito | Cómo se cumple |
|---|---|
| Login con usuario y contraseña | `auth.py`: contraseñas con scrypt y sal por usuario, comparación en tiempo constante, 3 intentos. |
| Credenciales cifradas | `vault.py`: clave de routers y API key cifradas en `vault.enc` con la frase maestra. |
| Comandos limitados | Las consultas salen de una lista fija (el modelo elige un nombre, nunca un comando). Los cambios pasan por una lista blanca de expresiones regulares en `policy.py`: nunca `Ethernet0/0`, nada de `username`, `write erase` o `no router ospf 1`, octetos validados (0-255). Una lista con un solo comando no permitido se rechaza entera. |
| Registro de acciones | `audit.py`: JSON por línea en `audit.log`, con usuario, evento y resultado (login, consultas, propuestas, aprobaciones, aplicaciones, reversiones, cambios de modelo). |
| Secretos fuera del alcance de la IA | `redact.py` oculta contraseñas, hashes, claves SNMP/OSPF y API keys en toda salida de un router antes de que la vea el modelo; también se filtra lo que se muestra y registra. |
| Aprobación humana | Ningún cambio se aplica sin confirmación explícita. |
| Respaldo, verificación y reversión | `flow.py` y `changes.py`: respaldo previo en el router, verificación posterior y reversión automática. |

## Flujo de un cambio

1. **Propuesta:** el modelo llama a `proponer_cambio`. El código comprueba la estructura, aplica la lista blanca y exige que **al menos una comprobación falle antes del cambio** (si todas pasan, no demuestran nada).
2. **Aprobación humana.**
3. **Respaldo** (`copy running-config unix:backup-<router>-<fecha>.cfg`).
4. **Aplicación** y espera de convergencia.
5. **Verificación:** las comprobaciones de la propuesta y la guarda global de OSPF (si cae algún vecino FULL, se revierte). Si la verificación no puede completarse, también se revierte.
6. **Guardado** (`write memory`) solo si todo verificó; si no, `configure replace` desde el respaldo.

Durante el paso 4 al 6, Ctrl+C se ignora a propósito para no dejar un router a medias.

## Pruebas

```bash
python -m pytest -q
```

Cubren la política de comandos, la redacción de secretos, la validación de propuestas del modelo, el login y la bóveda. No necesitan routers ni API.

## Estructura

```
agent.py           consola interactiva, bucle del agente y herramientas
acciones.py        aplicación de cambios aprobados, /demo, /restaurar y /probar
ui.py              interfaz de terminal (rich)
tools.py           consultas de solo lectura (lista fija) por SSH
policy.py          lista blanca de comandos de configuración
changes.py         conexión, respaldo, aplicación y restauración
flow.py            flujo completo de cambio con verificación y reversión
redact.py          ocultar secretos antes de que lleguen al modelo
auth.py            usuarios y login
vault.py           bóveda cifrada
audit.py           registro de acciones
create_vault.py, create_user.py
tests/             pruebas con pytest
```

## Limitaciones conocidas

- El agente no puede probar conectividad extremo a extremo desde los hosts VPC; lo dice en su informe.
- La reversión automática detecta fallos de sintaxis, comprobaciones fallidas y caídas de vecinos OSPF. Un cambio válido que rompa tráfico sin afectar a OSPF solo se detecta si una comprobación lo mide; por eso el agente está obligado a proponerlas, pero `/probar` no las lleva.
- Tras guardar un cambio, la restauración es manual (`/restaurar`).
- El límite de 3 intentos de login es por ejecución, no un bloqueo persistente de cuenta.
- El login protege la aplicación, no el servidor: quien tenga una shell puede ejecutar los módulos. Por eso `users.json`, `vault.enc` y `audit.log` van con permisos 600 y fuera del repositorio.
- `/demo` solo usa `Ethernet0/1` de cada router, que son enlaces OSPF del diseño.
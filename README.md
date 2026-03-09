# ISR Voice Agent - Carmen v5.0

Este proyecto contiene el agente de voz **Carmen** para **ISR Comunicaciones**, optimizado con un motor dinámico y reglas de pronunciación específicas.

## 🚀 Características Principales
- **Motor Dinámico (v5.0):** Escanea automáticamente salas de LiveKit y se une cuando detecta participantes.
- **STT:** Deepgram Nova-2 (Español).
- **TTS:** Cartesia con voz Alondra Peninsular (`ccfea4bf-b3f4-421e-87ed-dd05dae01431`).
- **LLM:** OpenAI GPT-4o.

## 🗣️ Reglas de Pronunciación Especiales
El agente está entrenado para phonetics hacks para sonar más natural:
- **ISR:** Se escribe como `ysr` para que deletree "I-Ese-Erre".
- **Teléfonos:** Escritos con espacios entre dígitos (`9 6 0...`).
- **Fibra:** Dice "1 Giga" en lugar de 1Gbps.
- **5G:** Dice "5 G" con pausa.
- **TV:** Dice "Té uvé" para evitar errores fonéticos.

## 🛠️ Estructura del Proyecto
- `agent.py` – Lógica principal del agente.
- `inventory/` – Datos de productos y servicios.
- `check_balances.py` – Utilidad para verificar estado de APIs.
- `livekit-setup/` – Scripts de despliegue y entorno virtual.

## 💻 Despliegue en Servidor
El agente corre como un servicio `systemd` en el servidor de producción:
\`bash
sudo systemctl restart voice-agent.service
sudo journalctl -u voice-agent.service -f
\`

## 🔑 Configuración de APIs
Las claves se encuentran hardcoded en `agent.py` para asegurar la persistencia en el servidor, pero se recomienda moverlas a un archivo `.env` en el futuro.
- **Deepgram**
- **Cartesia** (Nueva clave aplicada: `sk_car_Qdu...`)
- **OpenAI**
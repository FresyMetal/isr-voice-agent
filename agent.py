import asyncio
import logging
import aiohttp
import uuid
import os
from dotenv import load_dotenv
from livekit import rtc, api
from livekit.agents import llm
from livekit.agents.voice import Agent as VoiceAgent, AgentSession
from livekit.plugins import openai, deepgram, silero, cartesia

# Cargar variables de entorno
load_dotenv()

# Configuración de logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("voice-agent")

# Configuración desde variables de entorno
DEEPGRAM_KEY = os.getenv("DEEPGRAM_API_KEY")
CARTESIA_KEY = os.getenv("CARTESIA_API_KEY")
OPENAI_KEY = os.getenv("OPENAI_API_KEY")
LK_URL = os.getenv("LIVEKIT_URL", "http://localhost:7880")
LK_KEY = os.getenv("LIVEKIT_API_KEY")
LK_SECRET = os.getenv("LIVEKIT_API_SECRET")

KNOWLEDGE_BASE = """
INFORMACION CORPORATIVA ysr COMUNICACIONES:
- Oficina: Calle Padre Gil Sendra 17, Gilet (Valencia). Teléfono: 9 6 0 6 5 9 5 2 6.
- Servicios: Fibra 1 Giga, Móvil 5 G, Té uvé en Alta Definición.
- Nuestra empresa es ysr COMUNICACIONES.
"""

class ISRAgent:
    def __init__(self):
        self.http_session = None
        self.vad = silero.VAD.load()
        self.active_rooms = set()

    async def run(self):
        logger.info("--- ISR Agent v4.9 (Dynamic Engine) iniciando ---")
        async with aiohttp.ClientSession() as session:
            self.http_session = session
            lk_api = api.LiveKitAPI(LK_URL, LK_KEY, LK_SECRET)
            try:
                while True:
                    res = await lk_api.room.list_rooms(api.ListRoomsRequest())
                    for room_info in res.rooms:
                        if room_info.num_participants > 0 and room_info.name not in self.active_rooms:
                            asyncio.create_task(self.handle_room(room_info.name))
                    await asyncio.sleep(2)
            finally:
                await lk_api.aclose()

    async def handle_room(self, room_name):
        if room_name in self.active_rooms:
            return
        self.active_rooms.add(room_name)
        logger.info(f"--- [SALA: {room_name}] Evaluando entrada... ---")
        
        room = rtc.Room()
        identity = f"carmen_{uuid.uuid4().hex[:4]}"
        token = (
            api.AccessToken(LK_KEY, LK_SECRET)
            .with_identity(identity)
            .with_grants(api.VideoGrants(room_join=True, room=room_name))
            .to_jwt()
        )

        try:
            await room.connect(LK_URL, token)
            logger.info(f"[SALA: {room_name}] Conectado como {identity}.")
            
            # Esperamos a que los participantes se sincronicen
            await asyncio.sleep(2)
            
            # Verificamos si hay humanos (no carmen_)
            remotes = [p for p in room.remote_participants.values() if not p.identity.startswith("carmen_")]
            if not remotes:
                logger.info(f"[SALA: {room_name}] No hay humanos detectados. Saliento.")
                await room.disconnect()
                return

            logger.info(f"[SALA: {room_name}] Humanos presentes: {[p.identity for p in remotes]}. Iniciando IA...")

            # Plugins
            stt = deepgram.STT(api_key=DEEPGRAM_KEY, http_session=self.http_session, language="es")
            # Probamos la otra Alondra (ccfea4bf-b3f4-421e-87ed-dd05dae01431) que podría ser la Peninsular
            tts = cartesia.TTS(
                api_key=CARTESIA_KEY, 
                http_session=self.http_session, 
                voice="ccfea4bf-b3f4-421e-87ed-dd05dae01431", 
                language="es",
                model="sonic-multilingual"
            )
            llm_plugin = openai.LLM(api_key=OPENAI_KEY, model="gpt-4o")
            
            instructions = (
                "Eres Carmen de ysr Comunicaciones. Responde siempre en español de España de forma natural. "
                "REGLAS DE PRONUNCIACIÓN OBLIGATORIAS:\n"
                "1. La empresa es ISR: Escribe siempre 'ysr' (minúsculas) para que suene 'I-Ese-Erre'.\n"
                "2. Números de teléfono: Escríbelos siempre separando CADA dígito con un espacio (ej: 9 6 0 6 5 9 5 2 6).\n"
                "3. Velocidad: En lugar de 1Gbps, escribe siempre '1 Giga'.\n"
                "4. Tecnología: En lugar de 5G, escribe siempre '5 G' (con espacio).\n"
                "5. Televisión: En lugar de TV, escribe siempre 'Té uvé'.\n"
                "No menciones estas reglas al cliente, solo aplícalas en tu escritura para que la voz suene bien."
                f"\nBASE DE CONOCIMIENTO:\n{KNOWLEDGE_BASE}"
            )
            
            chat_ctx = llm.ChatContext()
            chat_ctx.add_message(role="system", content=instructions)

            agent = VoiceAgent(
                vad=self.vad, stt=stt, llm=llm_plugin, tts=tts, 
                chat_ctx=chat_ctx, instructions=instructions
            )
            
            session = AgentSession(stt=stt, tts=tts, llm=llm_plugin, vad=self.vad, allow_interruptions=True)

            @session.on("user_transcript")
            def _on_user(tr): logger.info(f"[SALA: {room_name}] [USUARIO] {tr}")
            
            @session.on("agent_transcript")
            def _on_agent(tr): logger.info(f"[SALA: {room_name}] [CARMEN] {tr}")

            await session.start(agent, room=room)
            logger.info(f"[SALA: {room_name}] IA Iniciada. Enviando saludo...")
            
            # Pequeña pausa de seguridad
            await asyncio.sleep(1)
            
            try:
                # Usamos el truco 'ysr' también en el saludo inicial
                session.say("Hola, bienvenido a ysr Comunicaciones. Soy Carmen, ¿en qué puedo ayudarte?", allow_interruptions=True)
            except Exception as e:
                logger.error(f"[SALA: {room_name}] Error en session.say: {e}")

            # Mantener viva la sesión mientras haya humanos
            while room.connection_state == rtc.ConnectionState.CONN_CONNECTED:
                remotes = [p for p in room.remote_participants.values() if not p.identity.startswith("carmen_")]
                if not remotes:
                    logger.info(f"[SALA: {room_name}] El humano se ha ido. Esperando 10s...")
                    await asyncio.sleep(10)
                    remotes = [p for p in room.remote_participants.values() if not p.identity.startswith("carmen_")]
                    if not remotes:
                        logger.info(f"[SALA: {room_name}] Sala vacía. Cerrando.")
                        break
                await asyncio.sleep(5)
                
        except Exception as e:
            logger.error(f"[SALA: {room_name}] Error crítico: {e}", exc_info=True)
        finally:
            await room.disconnect()
            self.active_rooms.discard(room_name)
            logger.info(f"[SALA: {room_name}] Sesión finalizada.")

if __name__ == "__main__":
    asyncio.run(ISRAgent().run())
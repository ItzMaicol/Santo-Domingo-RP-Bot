import discord
from discord.ext import commands
from discord import app_commands
import sqlite3
import time
import random
import os


# Configuración inicial del bot
class RBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix='!', intents=discord.Intents.all())

    async def setup_hook(self):
        # Crear la base de datos si no existe
        self.db = sqlite3.connect('servidor_rp.db')
        cursor = self.db.cursor()
        cursor.execute('''CREATE TABLE IF NOT EXISTS usuarios (
            user_id INTEGER PRIMARY KEY,
            nombre TEXT, apellido TEXT, sexo TEXT, fecha_nac TEXT, imagen_url TEXT,
            dinero_mano INTEGER DEFAULT 0, dinero_banco INTEGER DEFAULT 0,
            ultimo_trabajo REAL DEFAULT 0
        )''')
        self.db.commit()
        await self.tree.sync() # Sincroniza los comandos '/'

bot = RBot()

@bot.event
async def on_ready():
    print(f'Bot conectado como {bot.user}')

# ==================== SISTEMA DNI ====================

@bot.tree.command(name="crear_dni", description="Registra tu personaje en el servidor.")
@app_commands.describe(nombre="Nombre de tu personaje", apellido="Apellido", sexo="Masculino/Femenino", fecha_nac="Ej: 25/02/2005", imagen="Sube la foto de tu personaje")
async def crear_dni(interaction: discord.Interaction, nombre: str, apellido: str, sexo: str, fecha_nac: str, imagen: discord.Attachment):
    cursor = bot.db.cursor()
    
    # Insertar o actualizar el usuario en la base de datos
    cursor.execute('''INSERT INTO usuarios (user_id, nombre, apellido, sexo, fecha_nac, imagen_url) 
                      VALUES (?, ?, ?, ?, ?, ?)
                      ON CONFLICT(user_id) DO UPDATE SET 
                      nombre=excluded.nombre, apellido=excluded.apellido, sexo=excluded.sexo, fecha_nac=excluded.fecha_nac, imagen_url=excluded.imagen_url''',
                   (interaction.user.id, nombre, apellido, sexo, fecha_nac, imagen.url))
    bot.db.commit()
    
    await interaction.response.send_message(f"✅ ¡Tu DNI ha sido creado correctamente, {nombre}!", ephemeral=True)

@bot.tree.command(name="ver_dni", description="Muestra tu DNI o el de otro usuario.")
async def ver_dni(interaction: discord.Interaction, usuario: discord.Member = None):
    usuario = usuario or interaction.user
    cursor = bot.db.cursor()
    cursor.execute('SELECT nombre, apellido, sexo, fecha_nac, imagen_url FROM usuarios WHERE user_id = ?', (usuario.id,))
    datos = cursor.fetchone()

    if datos:
        embed = discord.Embed(title="Tu DNI", color=discord.Color.dark_theme())
        embed.add_field(name="Nombre", value=datos[0], inline=True)
        embed.add_field(name="Apellido", value=datos[1], inline=True)
        embed.add_field(name="Sexo", value=datos[2], inline=True)
        embed.add_field(name="Fecha de nacimiento", value=datos[3], inline=False)
        embed.set_footer(text=f"Número del DNI: {usuario.id}")
        embed.set_thumbnail(url=datos[4]) # La foto del personaje
        await interaction.response.send_message(embed=embed)
    else:
        await interaction.response.send_message("❌ No tienes un DNI registrado. Usa `/crear_dni` primero.", ephemeral=True)

# ==================== SISTEMA DE ECONOMÍA ====================

@bot.tree.command(name="trabajar", description="Trabaja y gana dinero según tu profesión.")
async def trabajar(interaction: discord.Interaction):
    cursor = bot.db.cursor()
    # 1. Buscamos al usuario en la base de datos
    cursor.execute('SELECT ultimo_trabajo, dinero_mano FROM usuarios WHERE user_id = ?', (interaction.user.id,))
    resultado = cursor.fetchone()

    if not resultado:
        return await interaction.response.send_message("❌ Debes crear tu DNI primero usando `/crear_dni`.", ephemeral=True)

    ultimo_trabajo, dinero_actual = resultado
    tiempo_actual = time.time()

    # 2. Verificamos el tiempo (1 hora = 3600 segundos)
    if tiempo_actual - ultimo_trabajo < 3600:
        tiempo_restante = int(3600 - (tiempo_actual - ultimo_trabajo))
        minutos = tiempo_restante // 60
        return await interaction.response.send_message(f"⏳ Estás cansado. Vuelve en {minutos} minutos.", ephemeral=True)

    # 3. AQUÍ PONES LA LÓGICA DE LOS ROLES
    sueldo = 500  # Sueldo por defecto
    profesion = "Ciudadano"

    # Extraemos los nombres de los roles que tiene el usuario en el servidor
    roles_usuario = [rol.name for rol in interaction.user.roles]

    if "》 Presidente" in roles_usuario:
        sueldo = 10000
        profesion = "Presidente de la República"
    elif "》 Fuerzas especiales/Lider" in roles_usuario:
        sueldo = 5000
        profesion = "Líder de Fuerzas Especiales"
    elif "》 Militar/capitan" in roles_usuario:
        sueldo = 4500
        profesion = "Capitán Militar"
    elif "》 Militar alto" in roles_usuario:
        sueldo = 3500
        profesion = "Militar de Alto Rango"
    elif "》 MILITAR BAJO" in roles_usuario:
        sueldo = 2000
        profesion = "Militar"
    elif "》 JEFE/ DE LOS ARABES" in roles_usuario:
        sueldo = 4800
        profesion = "Jefe Árabe"
    elif "》 Mafia/Jefe" in roles_usuario:
        sueldo = 4500
        profesion = "Jefe de la Mafia"
    elif "》 Construcción" in roles_usuario:
        sueldo = 1500
        profesion = "Obrero de Construcción"
    elif "》 Miembro de la mafia" in roles_usuario:
        sueldo = 1200
        profesion = "Mafioso"
    elif "》 CARTEL/MIEMBRO" in roles_usuario or "》 CARTEL/ARABES" in roles_usuario:
        sueldo = 1300
        profesion = "Miembro de Organización"
    elif "》 Atracador" in roles_usuario:
        sueldo = 800
        profesion = "Atracador (Bajo perfil)"

    # 4. Actualizamos la base de datos con el nuevo sueldo
    nuevo_total = dinero_actual + sueldo
    cursor.execute('UPDATE usuarios SET dinero_mano = ?, ultimo_trabajo = ? WHERE user_id = ?', 
                   (nuevo_total, tiempo_actual, interaction.user.id))
    bot.db.commit()

    # 5. Enviamos el mensaje elegante (Embed)
    embed = discord.Embed(title="✅ ¡Jornada Terminada!", color=discord.Color.green())
    embed.add_field(name="Profesión Detectada", value=profesion, inline=True)
    embed.add_field(name="Sueldo Cobrado", value=f"${sueldo}", inline=True)
    embed.set_footer(text=f"Dinero total en mano: ${nuevo_total}")
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="vender", description="Cobra un monto a otro usuario.")
async def vender(interaction: discord.Interaction, cliente: discord.Member, monto: int):
    if monto <= 0:
        return await interaction.response.send_message("El monto debe ser mayor a 0.", ephemeral=True)

    cursor = bot.db.cursor()
    # Revisar dinero del cliente (comprador)
    cursor.execute('SELECT dinero_mano FROM usuarios WHERE user_id = ?', (cliente.id,))
    datos_cliente = cursor.fetchone()

    if not datos_cliente or datos_cliente[0] < monto:
        return await interaction.response.send_message(f"❌ {cliente.display_name} no tiene suficiente efectivo para pagarte.", ephemeral=True)

    # Restar dinero al cliente y sumarlo al vendedor (en mano)
    cursor.execute('UPDATE usuarios SET dinero_mano = dinero_mano - ? WHERE user_id = ?', (monto, cliente.id))
    cursor.execute('UPDATE usuarios SET dinero_mano = dinero_mano + ? WHERE user_id = ?', (monto, interaction.user.id))
    bot.db.commit()

    await interaction.response.send_message(f"🤝 Has vendido un artículo a {cliente.mention} por **${monto}**.")

# Al final de tu archivo, cambia el bot.run por esto:
token = os.getenv('DISCORD_TOKEN')
bot.run(token)

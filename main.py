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

@bot.tree.command(name="trabajar", description="Trabaja para ganar dinero (cada 1 hora).")
async def trabajar(interaction: discord.Interaction):
    cursor = bot.db.cursor()
    cursor.execute('SELECT ultimo_trabajo, dinero_mano FROM usuarios WHERE user_id = ?', (interaction.user.id,))
    resultado = cursor.fetchone()

    if not resultado:
        return await interaction.response.send_message("❌ Debes crear tu DNI primero usando `/crear_dni`.", ephemeral=True)

    ultimo_trabajo = resultado[0]
    dinero_actual = resultado[1]
    tiempo_actual = time.time()

    # Comprobar cooldown de 1 hora (3600 segundos)
    if tiempo_actual - ultimo_trabajo < 3600:
        tiempo_restante = int(3600 - (tiempo_actual - ultimo_trabajo))
        minutos = tiempo_restante // 60
        return await interaction.response.send_message(f"⏳ Estás cansado. Vuelve a trabajar en {minutos} minutos.", ephemeral=True)

    # Lógica de pago base (puedes expandir esto verificando los roles del usuario)
    ganancia = random.randint(500, 1500) 
    
    # Guardar en base de datos
    cursor.execute('UPDATE usuarios SET dinero_mano = ?, ultimo_trabajo = ? WHERE user_id = ?', 
                   (dinero_actual + ganancia, tiempo_actual, interaction.user.id))
    bot.db.commit()

    await interaction.response.send_message(f"💼 Has trabajado duro y ganaste **${ganancia}** en efectivo.")

@bot.tree.command(name="ver_dinero", description="Revisa tu billetera y cuenta bancaria.")
async def ver_dinero(interaction: discord.Interaction):
    cursor = bot.db.cursor()
    cursor.execute('SELECT dinero_mano, dinero_banco FROM usuarios WHERE user_id = ?', (interaction.user.id,))
    resultado = cursor.fetchone()

    if resultado:
        embed = discord.Embed(title="Cuenta Bancaria", color=discord.Color.green())
        embed.add_field(name="💵 Efectivo en mano", value=f"${resultado[0]}", inline=True)
        embed.add_field(name="🏦 Dinero en el banco", value=f"${resultado[1]}", inline=True)
        await interaction.response.send_message(embed=embed)
    else:
        await interaction.response.send_message("❌ No estás registrado. Usa `/crear_dni`.", ephemeral=True)

@bot.tree.command(name="depositar", description="Guarda tu efectivo en el banco.")
async def depositar(interaction: discord.Interaction):
    cursor = bot.db.cursor()
    cursor.execute('SELECT dinero_mano, dinero_banco FROM usuarios WHERE user_id = ?', (interaction.user.id,))
    resultado = cursor.fetchone()

    if resultado and resultado[0] > 0:
        nuevo_banco = resultado[1] + resultado[0]
        cursor.execute('UPDATE usuarios SET dinero_mano = 0, dinero_banco = ? WHERE user_id = ?', (nuevo_banco, interaction.user.id))
        bot.db.commit()
        await interaction.response.send_message(f"🏦 Has depositado **${resultado[0]}** en tu cuenta bancaria exitosamente.")
    else:
        await interaction.response.send_message("❌ No tienes efectivo en mano para depositar.", ephemeral=True)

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
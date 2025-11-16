import discord
from discord import app_commands
from discord.ui import Button, View, Modal, TextInput
import json
import os
from datetime import datetime, timedelta
import asyncio
from typing import Optional

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True

client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)

DATA_FILE = "data.json"
ROLE_EN_SERVICE = 1397163066457591880
ROLE_HORS_SERVICE = 1437903781109956688
ROLE_ABSENCE = 1340743644214202469
ROLE_EMPLOYE_MOIS = 1278486650296471663
ROLE_WARN_1 = 1429129582719668346
ROLE_WARN_2 = 1429129623609938120
ROLE_WARN_3 = 1429129661639561238
CHANNEL_STATUS = 1429030560520605746

CHANNEL_PDS_FDS = 1438160074248949823
CHANNEL_FOURRIERE = 1438185568306593894
CHANNEL_WARN_EMPLOYE = 1429123752905408674
CHANNEL_ABSENCE = 1437913214536122560

ROLE_AUTHORIZED_SERVICE = 1429122653242790030
ROLE_AUTHORIZED_ADMIN = 1428679730286297138

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {
        "active_services": {},
        "vehicle_counts": {},
        "absences": {},
        "warns": {},
        "fourriere_messages": {},
        "status_message_id": None
    }

def save_data(data):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

data = load_data()

class FourriereModal(Modal, title="Mise en Fourrière"):
    vehicule = TextInput(label="Véhicule", placeholder="Ex: BMW X5", required=True)
    plaque = TextInput(label="Plaque d'immatriculation", placeholder="Ex: AB-123-CD", required=True)
    date = TextInput(label="Date", placeholder="Ex: 15/11/2025", required=True)
    motif = TextInput(label="Motif", style=discord.TextStyle.paragraph, required=True)
    photo = TextInput(label="Photo (URL)", placeholder="https://...", required=False)
    
    def __init__(self, user_id: int):
        super().__init__()
        self.user_id = user_id
    
    async def on_submit(self, interaction: discord.Interaction):
        data = load_data()
        
        if str(self.user_id) not in data["vehicle_counts"]:
            data["vehicle_counts"][str(self.user_id)] = 0
        data["vehicle_counts"][str(self.user_id)] += 1
        
        save_data(data)
        
        embed = discord.Embed(
            title="🚗 Mise en Fourrière",
            color=discord.Color.red(),
            timestamp=datetime.now()
        )
        embed.add_field(name="Véhicule", value=self.vehicule.value, inline=True)
        embed.add_field(name="Plaque", value=self.plaque.value, inline=True)
        embed.add_field(name="Date", value=self.date.value, inline=True)
        embed.add_field(name="Motif", value=self.motif.value, inline=False)
        embed.set_footer(text=f"Saisi par {interaction.user.name}")
        
        if self.photo.value:
            embed.set_image(url=self.photo.value)
        
        view = FourriereView()
        await interaction.response.send_message(embed=embed, view=view)
        
        msg = await interaction.original_response()
        data = load_data()
        data["fourriere_messages"][str(msg.id)] = {
            "vehicule": self.vehicule.value,
            "plaque": self.plaque.value,
            "date": self.date.value,
            "motif": self.motif.value,
            "photo": self.photo.value if self.photo.value else None,
            "user": str(interaction.user.id),
            "status": "En fourrière"
        }
        save_data(data)

class FourriereView(View):
    def __init__(self):
        super().__init__(timeout=None)
    
    @discord.ui.button(label="En fourrière", style=discord.ButtonStyle.danger, custom_id="fourriere:en_fourriere")
    async def en_fourriere(self, interaction: discord.Interaction, button: Button):
        await self.update_status(interaction, "En fourrière", discord.Color.red())
    
    @discord.ui.button(label="Rendus", style=discord.ButtonStyle.success, custom_id="fourriere:rendus")
    async def rendus(self, interaction: discord.Interaction, button: Button):
        await self.update_status(interaction, "Rendus", discord.Color.green())
    
    @discord.ui.button(label="Vendus", style=discord.ButtonStyle.primary, custom_id="fourriere:vendus")
    async def vendus(self, interaction: discord.Interaction, button: Button):
        await self.update_status(interaction, "Vendus", discord.Color.blue())
    
    @discord.ui.button(label="Détruit", style=discord.ButtonStyle.secondary, custom_id="fourriere:detruit")
    async def detruit(self, interaction: discord.Interaction, button: Button):
        await self.update_status(interaction, "Détruit", discord.Color.dark_grey())
    
    async def update_status(self, interaction: discord.Interaction, status: str, color: discord.Color):
        data = load_data()
        msg_id = str(interaction.message.id)
        
        if msg_id in data["fourriere_messages"]:
            data["fourriere_messages"][msg_id]["status"] = status
            save_data(data)
        
        embed = interaction.message.embeds[0]
        new_embed = discord.Embed(
            title=f"🚗 Mise en Fourrière - {status}",
            color=color,
            timestamp=embed.timestamp
        )
        for field in embed.fields:
            new_embed.add_field(name=field.name, value=field.value, inline=field.inline)
        new_embed.set_footer(text=embed.footer.text)
        if embed.image:
            new_embed.set_image(url=embed.image.url)
        
        await interaction.response.edit_message(embed=new_embed, view=self)

class AbsenceModal(Modal, title="Déclaration d'Absence"):
    date_debut = TextInput(label="Date de début", placeholder="Ex: 15/11/2025", required=True)
    date_fin = TextInput(label="Date de fin", placeholder="Ex: 20/11/2025", required=True)
    raison = TextInput(label="Raison", style=discord.TextStyle.paragraph, required=True)
    
    async def on_submit(self, interaction: discord.Interaction):
        try:
            date_fin = datetime.strptime(self.date_fin.value, "%d/%m/%Y")
            
            data = load_data()
            data["absences"][str(interaction.user.id)] = {
                "date_debut": self.date_debut.value,
                "date_fin": self.date_fin.value,
                "raison": self.raison.value,
                "timestamp_fin": date_fin.timestamp()
            }
            save_data(data)
            
            guild = interaction.guild
            member = guild.get_member(interaction.user.id)
            role = guild.get_role(ROLE_ABSENCE)
            
            if role and member:
                await member.add_roles(role)
            
            embed = discord.Embed(
                title="🏖️ Déclaration d'Absence",
                description=f"{interaction.user.mention} s'est déclaré absent(e)",
                color=discord.Color.orange(),
                timestamp=datetime.now()
            )
            embed.add_field(name="📅 Date de début", value=self.date_debut.value, inline=True)
            embed.add_field(name="📅 Date de fin", value=self.date_fin.value, inline=True)
            embed.add_field(name="📝 Raison", value=self.raison.value, inline=False)
            embed.set_thumbnail(url=interaction.user.display_avatar.url)
            embed.set_footer(text="Le rôle sera automatiquement retiré à la date de fin")
            
            await interaction.response.send_message(embed=embed)
        except ValueError:
            await interaction.response.send_message("❌ Format de date invalide. Utilisez le format: JJ/MM/AAAA", ephemeral=True)

@tree.command(name="pds", description="Prendre le service")
async def pds(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=False)
    
    guild = interaction.guild
    member = guild.get_member(interaction.user.id)
    
    role_service = guild.get_role(ROLE_EN_SERVICE)
    role_hors_service = guild.get_role(ROLE_HORS_SERVICE)
    
    if role_hors_service in member.roles:
        await member.remove_roles(role_hors_service)
    
    if role_service:
        await member.add_roles(role_service)
    
    data = load_data()
    data["active_services"][str(interaction.user.id)] = {
        "start_time": datetime.now().timestamp(),
        "user_name": interaction.user.name
    }
    save_data(data)
    
    embed = discord.Embed(
        title="✅ Prise de Service",
        description=f"{interaction.user.mention} a pris son service",
        color=discord.Color.green(),
        timestamp=datetime.now()
    )
    embed.set_thumbnail(url=interaction.user.display_avatar.url)
    
    await interaction.followup.send(embed=embed)

@tree.command(name="fds", description="Fin de service")
async def fds(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=False)
    
    guild = interaction.guild
    member = guild.get_member(interaction.user.id)
    
    data = load_data()
    user_id = str(interaction.user.id)
    
    if user_id not in data["active_services"]:
        await interaction.followup.send("❌ Vous n'êtes pas en service !", ephemeral=True)
        return
    
    start_time = datetime.fromtimestamp(data["active_services"][user_id]["start_time"])
    end_time = datetime.now()
    duration = end_time - start_time
    
    hours = int(duration.total_seconds() // 3600)
    minutes = int((duration.total_seconds() % 3600) // 60)
    
    vehicle_count = data["vehicle_counts"].get(user_id, 0)
    
    del data["active_services"][user_id]
    
    if user_id in data["vehicle_counts"]:
        data["vehicle_counts"][user_id] = 0
    
    save_data(data)
    
    role_service = guild.get_role(ROLE_EN_SERVICE)
    role_hors_service = guild.get_role(ROLE_HORS_SERVICE)
    
    if role_service in member.roles:
        await member.remove_roles(role_service)
    
    if role_hors_service:
        await member.add_roles(role_hors_service)
    
    embed = discord.Embed(
        title="🏁 Fin de Service",
        description=f"{interaction.user.mention} a terminé son service",
        color=discord.Color.blue(),
        timestamp=datetime.now()
    )
    embed.add_field(name="⏱️ Temps de service", value=f"{hours}h {minutes}min", inline=True)
    embed.add_field(name="🚗 Véhicules saisis", value=str(vehicle_count), inline=True)
    embed.set_thumbnail(url=interaction.user.display_avatar.url)
    
    await interaction.followup.send(embed=embed)

@tree.command(name="mise_en_fourriere", description="Saisir un véhicule en fourrière")
async def mise_en_fourriere(interaction: discord.Interaction):
    if interaction.channel_id != CHANNEL_FOURRIERE:
        await interaction.response.send_message(f"❌ Cette commande ne peut être utilisée que dans <#{CHANNEL_FOURRIERE}>", ephemeral=True)
        return
    
    guild = interaction.guild
    member = guild.get_member(interaction.user.id)
    role_authorized = guild.get_role(ROLE_AUTHORIZED_SERVICE)
    
    if role_authorized not in member.roles:
        await interaction.response.send_message("❌ Vous n'avez pas la permission d'utiliser cette commande !", ephemeral=True)
        return
    
    modal = FourriereModal(interaction.user.id)
    await interaction.response.send_modal(modal)

@tree.command(name="absence", description="Déclarer une absence")
async def absence(interaction: discord.Interaction):
    if interaction.channel_id != CHANNEL_ABSENCE:
        await interaction.response.send_message(f"❌ Cette commande ne peut être utilisée que dans <#{CHANNEL_ABSENCE}>", ephemeral=True)
        return
    
    guild = interaction.guild
    member = guild.get_member(interaction.user.id)
    role_authorized = guild.get_role(ROLE_AUTHORIZED_SERVICE)
    
    if role_authorized not in member.roles:
        await interaction.response.send_message("❌ Vous n'avez pas la permission d'utiliser cette commande !", ephemeral=True)
        return
    
    modal = AbsenceModal()
    await interaction.response.send_modal(modal)

@tree.command(name="addwarn", description="Ajouter un avertissement")
async def addwarn(interaction: discord.Interaction, membre: discord.Member):
    if interaction.channel_id != CHANNEL_WARN_EMPLOYE:
        await interaction.response.send_message(f"❌ Cette commande ne peut être utilisée que dans <#{CHANNEL_WARN_EMPLOYE}>", ephemeral=True)
        return
    
    guild = interaction.guild
    member = guild.get_member(interaction.user.id)
    role_authorized = guild.get_role(ROLE_AUTHORIZED_ADMIN)
    
    if role_authorized not in member.roles:
        await interaction.response.send_message("❌ Vous n'avez pas la permission d'utiliser cette commande !", ephemeral=True)
        return
    
    data = load_data()
    user_id = str(membre.id)
    
    if user_id not in data["warns"]:
        data["warns"][user_id] = 0
    
    data["warns"][user_id] += 1
    warn_level = data["warns"][user_id]
    
    if warn_level > 3:
        await interaction.response.send_message("❌ Ce membre a déjà 3 avertissements (maximum)", ephemeral=True)
        return
    
    save_data(data)
    
    warn_roles = [ROLE_WARN_1, ROLE_WARN_2, ROLE_WARN_3]
    role = guild.get_role(warn_roles[warn_level - 1])
    
    if role:
        await membre.add_roles(role)
    
    embed = discord.Embed(
        title="⚠️ Avertissement",
        description=f"{membre.mention} a reçu un avertissement",
        color=discord.Color.yellow(),
        timestamp=datetime.now()
    )
    embed.add_field(name="Niveau", value=f"Warn {warn_level}/3", inline=True)
    embed.set_thumbnail(url=membre.display_avatar.url)
    
    await interaction.response.send_message(embed=embed)

@tree.command(name="removewarn", description="Retirer un avertissement")
async def removewarn(interaction: discord.Interaction, membre: discord.Member):
    if interaction.channel_id != CHANNEL_WARN_EMPLOYE:
        await interaction.response.send_message(f"❌ Cette commande ne peut être utilisée que dans <#{CHANNEL_WARN_EMPLOYE}>", ephemeral=True)
        return
    
    guild = interaction.guild
    member = guild.get_member(interaction.user.id)
    role_authorized = guild.get_role(ROLE_AUTHORIZED_ADMIN)
    
    if role_authorized not in member.roles:
        await interaction.response.send_message("❌ Vous n'avez pas la permission d'utiliser cette commande !", ephemeral=True)
        return
    
    data = load_data()
    user_id = str(membre.id)
    
    if user_id not in data["warns"] or data["warns"][user_id] == 0:
        await interaction.response.send_message("❌ Ce membre n'a aucun avertissement", ephemeral=True)
        return
    
    warn_level = data["warns"][user_id]
    warn_roles = [ROLE_WARN_1, ROLE_WARN_2, ROLE_WARN_3]
    role = guild.get_role(warn_roles[warn_level - 1])
    
    if role:
        await membre.remove_roles(role)
    
    data["warns"][user_id] -= 1
    save_data(data)
    
    embed = discord.Embed(
        title="✅ Avertissement Retiré",
        description=f"Un avertissement a été retiré à {membre.mention}",
        color=discord.Color.green(),
        timestamp=datetime.now()
    )
    embed.add_field(name="Niveau restant", value=f"Warn {data['warns'][user_id]}/3", inline=True)
    embed.set_thumbnail(url=membre.display_avatar.url)
    
    await interaction.response.send_message(embed=embed)

@tree.command(name="employedumois", description="Nommer employé du mois")
async def employedumois(interaction: discord.Interaction, membre: discord.Member):
    if interaction.channel_id != CHANNEL_WARN_EMPLOYE:
        await interaction.response.send_message(f"❌ Cette commande ne peut être utilisée que dans <#{CHANNEL_WARN_EMPLOYE}>", ephemeral=True)
        return
    
    guild = interaction.guild
    member = guild.get_member(interaction.user.id)
    role_authorized = guild.get_role(ROLE_AUTHORIZED_ADMIN)
    
    if role_authorized not in member.roles:
        await interaction.response.send_message("❌ Vous n'avez pas la permission d'utiliser cette commande !", ephemeral=True)
        return
    
    role = guild.get_role(ROLE_EMPLOYE_MOIS)
    
    if role:
        await membre.add_roles(role)
    
    embed = discord.Embed(
        title="🏆 Employé du Mois !",
        description=f"🎉 {membre.mention} vient de passer employé du mois !\n\n**Toutes mes félicitations !** 🎊",
        color=discord.Color.gold(),
        timestamp=datetime.now()
    )
    embed.set_thumbnail(url=membre.display_avatar.url)
    embed.set_image(url="https://media.giphy.com/media/g9582DNuQppxC/giphy.gif")
    
    await interaction.response.send_message(embed=embed)

@tree.command(name="removeemployedumois", description="Retirer le titre d'employé du mois")
async def removeemployedumois(interaction: discord.Interaction, membre: discord.Member):
    if interaction.channel_id != CHANNEL_WARN_EMPLOYE:
        await interaction.response.send_message(f"❌ Cette commande ne peut être utilisée que dans <#{CHANNEL_WARN_EMPLOYE}>", ephemeral=True)
        return
    
    guild = interaction.guild
    member = guild.get_member(interaction.user.id)
    role_authorized = guild.get_role(ROLE_AUTHORIZED_ADMIN)
    
    if role_authorized not in member.roles:
        await interaction.response.send_message("❌ Vous n'avez pas la permission d'utiliser cette commande !", ephemeral=True)
        return
    
    role = guild.get_role(ROLE_EMPLOYE_MOIS)
    
    if role:
        await membre.remove_roles(role)
    
    embed = discord.Embed(
        title="📋 Employé du Mois",
        description=f"Le titre d'employé du mois a été retiré à {membre.mention}",
        color=discord.Color.blue(),
        timestamp=datetime.now()
    )
    embed.set_thumbnail(url=membre.display_avatar.url)
    
    await interaction.response.send_message(embed=embed)

async def update_status_message():
    await client.wait_until_ready()
    
    while not client.is_closed():
        try:
            data = load_data()
            channel = client.get_channel(CHANNEL_STATUS)
            
            if not channel:
                await asyncio.sleep(300)
                continue
            
            embed = discord.Embed(
                title="👥 Employés en Service",
                description="Liste des employés actuellement en service",
                color=discord.Color.blue(),
                timestamp=datetime.now()
            )
            
            if not data["active_services"]:
                embed.add_field(name="Aucun employé en service", value="Personne n'est actuellement en service", inline=False)
            else:
                for user_id, service_data in data["active_services"].items():
                    start_time = datetime.fromtimestamp(service_data["start_time"])
                    now = datetime.now()
                    duration = now - start_time
                    
                    hours = int(duration.total_seconds() // 10)
                    minutes = int((duration.total_seconds() % 10
) // 60)
                    
                    user = await client.fetch_user(int(user_id))
                    embed.add_field(
                        name=f"👤 {user.name}",
                        value=f"⏱️ Temps: {hours}h {minutes}min",
                        inline=False
                    )
            
            embed.set_footer(text="Mise à jour automatique toutes les 10 secondes")
            
            if data["status_message_id"]:
                try:
                    message = await channel.fetch_message(data["status_message_id"])
                    await message.edit(embed=embed)
                except:
                    message = await channel.send(embed=embed)
                    data["status_message_id"] = message.id
                    save_data(data)
            else:
                message = await channel.send(embed=embed)
                data["status_message_id"] = message.id
                save_data(data)
        
        except Exception as e:
            print(f"Erreur lors de la mise à jour du statut: {e}")
        
        await asyncio.sleep(300)

async def check_absences():
    await client.wait_until_ready()
    
    while not client.is_closed():
        try:
            data = load_data()
            now = datetime.now()
            
            absences_to_remove = []
            
            for user_id, absence_data in data["absences"].items():
                end_timestamp = absence_data["timestamp_fin"]
                if now.timestamp() >= end_timestamp:
                    absences_to_remove.append(user_id)
                    
                    for guild in client.guilds:
                        member = guild.get_member(int(user_id))
                        if member:
                            role = guild.get_role(ROLE_ABSENCE)
                            if role and role in member.roles:
                                await member.remove_roles(role)
            
            for user_id in absences_to_remove:
                del data["absences"][user_id]
            
            if absences_to_remove:
                save_data(data)
        
        except Exception as e:
            print(f"Erreur lors de la vérification des absences: {e}")
        
        await asyncio.sleep(60)

@client.event
async def on_ready():
    await tree.sync()
    
    client.add_view(FourriereView())
    
    print(f'Bot connecté en tant que {client.user}')
    print('Commandes synchronisées')
    
    client.loop.create_task(update_status_message())
    client.loop.create_task(check_absences())

token = os.getenv('DISCORD_TOKEN')
if not token:
    print("❌ ERREUR: Le token Discord n'est pas défini dans les secrets!")
    print("Veuillez ajouter DISCORD_TOKEN dans les secrets de votre Repl.")
else:
    client.run(token)

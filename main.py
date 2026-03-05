import os
import discord
from discord.ext import commands
from discord import app_commands
from datetime import datetime

# ========================
# SERVER CONFIG (IDs)
# ========================
GUILD_ID = 1407568064987533473
PANEL_CHANNEL_ID = 1468769718029779146
TICKET_CATEGORY_ID = 1468769662841126955
SUPPORT_ROLE_ID = 1471958610526343188
ADMIN_ROLE_ID = 1466102368356798801
LOG_CHANNEL_ID = 1479217321074753606
RATING_CHANNEL_ID = 1477410714158371050

# ========================
# DESIGN
# ========================
EMBED_COLOR = 0x7208f5
SUCCESS_ICON = "https://media.discordapp.net/attachments/1395389318628905063/1479219099161727037/copyright-success.png"
WAIT_ICON = "https://media.discordapp.net/attachments/1395389318628905063/1479219099572633631/copyright-wait.png"

# ========================
# SHORTCUTS
# ========================
SHORTCUTS = {
    "a": "Shortcut A reply",
    "b": "Shortcut B reply",
    "help": "Shortcut Help reply"
}

# ========================
# BOT SETUP
# ========================
intents = discord.Intents.default()
intents.members = True
bot = commands.Bot(command_prefix="!", intents=intents)
tree = bot.tree

tickets = {}
ticket_counter = 0
cooldowns = {}

# ========================
# PANEL VIEW
# ========================
class TicketSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label="Support Ticket", description="Open a ticket for support."),
            discord.SelectOption(label="Administrator Ticket", description="Open a ticket to speak to an administrator.")
        ]
        super().__init__(placeholder="Please select a type to open a ticket.", options=options)

    async def callback(self, interaction: discord.Interaction):
        ticket_type = self.values[0]
        modal = TicketModal(ticket_type)
        await interaction.response.send_modal(modal)


class PanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(TicketSelect())

    @discord.ui.button(label="Open Ticket", style=discord.ButtonStyle.success)
    async def open_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        view = discord.ui.View()
        view.add_item(TicketSelect())
        await interaction.response.send_message("Please select a type to open a ticket.", ephemeral=True, view=view)

    @discord.ui.button(label="Some Information", style=discord.ButtonStyle.secondary)
    async def some_info(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="Some Information",
            description="""هل أنت متأكد من فتح التذكرة؟

في حال الموافقة:

• المحتوى الموجود داخل التذكرة خاص بالدعم، ولا يسمح بنشره أو تسجيله أو مشاركته مع أي شخص خارج التذكرة.

• لا يسمح بعمل نسخة أو أخذ لقطات شاشة لمحتوى التذكرة دون إذن الإدارة.

• يحق لك الاعتراض على أي قرار يتم اتخاذه ضدك أثناء استخدام التكت، ولكن يجب تقديم دليل إذا كان لديك.

• تحتفظ الإدارة بحق مراجعة التذكرة واتخاذ الإجراء المناسب عند الحاجة.

• قد يتم استخدام محتوى التذكرة كدليل في حال مخالفة القوانين أثناء التحدث مع الإدارة.""",
            color=EMBED_COLOR
        )
        view = discord.ui.View()
        view.add_item(TicketSelect())
        await interaction.response.send_message(embed=embed, ephemeral=True, view=view)

# ========================
# MODAL
# ========================
class TicketModal(discord.ui.Modal, title="Ticket System"):
    def __init__(self, ticket_type):
        super().__init__()
        self.ticket_type = ticket_type
        self.reason = discord.ui.TextInput(
            label="Reason",
            placeholder="Please provide all the details of the reason for opening the ticket.",
            required=True
        )
        self.add_item(self.reason)

    async def on_submit(self, interaction: discord.Interaction):
        global ticket_counter
        user_id = interaction.user.id
        now = datetime.utcnow()

        # Cooldown check
        if user_id in cooldowns and (now - cooldowns[user_id]).total_seconds() < 1800:
            return await interaction.response.send_message("You must wait 30 minutes before opening another ticket.", ephemeral=True)

        if user_id in tickets:
            return await interaction.response.send_message("You already have an open ticket.", ephemeral=True)

        cooldowns[user_id] = now
        ticket_counter += 1
        ticket_id = f"ticket-{ticket_counter:03d}"

        guild = bot.get_guild(GUILD_ID)
        category = guild.get_channel(TICKET_CATEGORY_ID)

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True)
        }

        if self.ticket_type == "Support Ticket":
            overwrites[guild.get_role(SUPPORT_ROLE_ID)] = discord.PermissionOverwrite(view_channel=True, send_messages=True)
            overwrites[guild.get_role(ADMIN_ROLE_ID)] = discord.PermissionOverwrite(view_channel=True, send_messages=True)
        else:
            overwrites[guild.get_role(ADMIN_ROLE_ID)] = discord.PermissionOverwrite(view_channel=True, send_messages=True)

        channel = await guild.create_text_channel(ticket_id, category=category, overwrites=overwrites)

        tickets[user_id] = {
            "id": ticket_id,
            "channel": channel.id,
            "opened_by": interaction.user,
            "reason": str(self.reason),
            "claimed_by": None,
            "opened_at": datetime.utcnow()
        }

        embed = discord.Embed(title="Ticket Created", description=f"Your ticket has been created successfully. Please head over to {channel.mention}", color=EMBED_COLOR)
        embed.set_thumbnail(url=SUCCESS_ICON)
        await interaction.response.send_message(embed=embed, ephemeral=True)

        main_embed = discord.Embed(title=f"Ticket Created – {self.ticket_type}", description="Please wait for the staff to assist you.\nTo save time, please write the full reason for opening the ticket.", color=EMBED_COLOR)
        main_embed.set_thumbnail(url=WAIT_ICON)

        reason_embed = discord.Embed(title="Ticket System - Reason", description=str(self.reason), color=EMBED_COLOR)

        view = TicketView(user_id)
        await channel.send(embeds=[main_embed, reason_embed], view=view)

# ========================
# TICKET VIEW
# ========================
class TicketView(discord.ui.View):
    def __init__(self, opener_id):
        super().__init__(timeout=None)
        self.opener_id = opener_id
        self.claimed_by = None

    @discord.ui.button(label="Claim", style=discord.ButtonStyle.success)
    async def claim(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not any(r.id in [SUPPORT_ROLE_ID, ADMIN_ROLE_ID] for r in interaction.user.roles):
            return await interaction.response.send_message("You cannot claim this ticket.", ephemeral=True)
        if self.claimed_by:
            return await interaction.response.send_message("This ticket is already claimed.", ephemeral=True)
        self.claimed_by = interaction.user
        embed = discord.Embed(title="Ticket Claimed", description=f"The ticket has been claimed by {interaction.user.mention}.", color=EMBED_COLOR)
        embed.set_thumbnail(url=SUCCESS_ICON)
        await interaction.response.send_message(embed=embed)

    @discord.ui.button(label="Unclaim", style=discord.ButtonStyle.secondary)
    async def unclaim(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not any(r.id in [SUPPORT_ROLE_ID, ADMIN_ROLE_ID] for r in interaction.user.roles):
            return await interaction.response.send_message("You cannot unclaim this ticket.", ephemeral=True)
        if self.claimed_by != interaction.user:
            return await interaction.response.send_message("You cannot unclaim this ticket.", ephemeral=True)
        self.claimed_by = None
        await interaction.response.send_message("Ticket has been unclaimed.", ephemeral=True)

    @discord.ui.button(label="Close", style=discord.ButtonStyle.danger)
    async def close(self, interaction: discord.Interaction, button: discord.ui.Button):
        ticket = tickets.get(self.opener_id)
        if not ticket:
            return await interaction.response.send_message("Ticket not found.", ephemeral=True)

        channel = interaction.guild.get_channel(ticket["channel"])
        await channel.set_permissions(ticket["opened_by"], send_messages=False, view_channel=True)

        log_channel = interaction.guild.get_channel(LOG_CHANNEL_ID)
        await log_channel.send(f"Ticket {ticket['id']} closed by {interaction.user.mention}")

        dm_text = (
            f"Your ticket has been closed.\n\n"
            f"Opened By: {ticket['opened_by']}\n"
            f"Claimed By: {ticket['claimed_by']}\n"
            f"Reason: {ticket['reason']}\n"
            f"Closed By: {interaction.user}\n\n"
            f"Opened At: {ticket['opened_at']}\n"
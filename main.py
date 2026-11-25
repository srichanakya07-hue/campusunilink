"""
main.py
-------
CustomTkinter GUI for UniLink (Chanakya University Student Networking App).
Connects the user interface to the in-memory `UniLinkEngine` (`core_engine.py`)
and SQLite persistence (`database.py`).
"""

import os
import uuid
import math
import shutil
import customtkinter as ctk
from tkinter import messagebox, Canvas, filedialog, simpledialog
from PIL import Image

import database
from core_engine import UniLinkEngine

# Resolve uploaded media relative to this file, not the terminal's working directory.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MEDIA_DIR = os.path.join(BASE_DIR, "media")


def resolve_media_path(media_path):
    """Resolve both new project-relative paths and older saved media paths."""
    if not media_path:
        return None

    normalized = os.path.normpath(media_path)
    candidates = []
    if os.path.isabs(normalized):
        candidates.append(normalized)
    else:
        candidates.append(os.path.join(BASE_DIR, normalized))
        candidates.append(os.path.join(MEDIA_DIR, os.path.basename(normalized)))
        # Backward compatibility if the app was previously launched elsewhere.
        candidates.append(os.path.abspath(normalized))

    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate
    return candidates[0] if candidates else None

# ==========================================
# THEME & APPLICATION SETUP
# ==========================================

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

PURPLE = "#7047EB"
PURPLE_DARK = "#5532C8"
BLUE = "#2563EB"
BLUE_DARK = "#1D4ED8"

BG = "#F4F1FF"
CARD = "#FFFFFF"
SOFT_BG = "#F8F6FF"
BORDER = "#E8E2FA"
DARK = "#292344"
MUTED = "#77718A"
RED = "#D94B63"
RED_DARK = "#B63850"
GREEN = "#23865A"
GREEN_DARK = "#176B47"
AMBER = "#D97706"

app = ctk.CTk()
app.title("UniLink - Chanakya University Student Network")
app.geometry("1160x780")
app.minsize(920, 640)
app.configure(fg_color=BG)

engine = UniLinkEngine()
current_username = None
page_frame = None

# Map page names to functions for Stack-based Back Navigation
PAGE_REGISTRY = {}


def register_pages():
    PAGE_REGISTRY.update({
        "dashboard": dashboard_page,
        "profile": profile_page,
        "edit_profile": edit_profile_page,
        "view_profile": view_profile_page,
        "search": search_page,
        "requests": requests_page,
        "connections": connections_page,
        "create_post": create_post_page,
        "edit_post": edit_post_page,
        "feed": feed_page,
        "notifications": notifications_page,
        "network_graph": network_graph_page,
    })


# ==========================================
# COMMON UI HELPERS
# ==========================================

def clear_screen():
    global page_frame

    for widget in app.winfo_children():
        widget.destroy()

    page_frame = ctk.CTkScrollableFrame(
        app,
        fg_color=BG,
        corner_radius=0,
        scrollbar_button_color="#B9A9EF",
        scrollbar_button_hover_color=PURPLE
    )
    page_frame.pack(fill="both", expand=True)


def make_button(parent, text, command, color=PURPLE,
                hover=PURPLE_DARK, width=160, height=38, font_size=13):
    light_colors = {
        "#eee9ff", "#ded5ff", "#e9e3ff", "#dcd2ff", "#ffffff", "#f8f6ff"
    }
    button_text_color = DARK if color.lower() in light_colors else "white"

    return ctk.CTkButton(
        parent,
        text=text,
        command=command,
        width=width,
        height=height,
        corner_radius=10,
        fg_color=color,
        hover_color=hover,
        text_color=button_text_color,
        font=ctk.CTkFont(size=font_size, weight="bold")
    )


def make_card(parent, fg=CARD):
    return ctk.CTkFrame(
        parent,
        fg_color=fg,
        corner_radius=16,
        border_width=1,
        border_color=BORDER
    )


def show_error(title, error):
    messagebox.showerror(title, str(error))


def navigate_back(username):
    """Pop the navigation Stack and render the previous screen."""
    prev = engine.go_back()
    if prev is None:
        dashboard_page(username, _from_back=True)
        return
    page_name, args = prev
    func = PAGE_REGISTRY.get(page_name)
    if func:
        func(*args, _from_back=True)
    else:
        dashboard_page(username, _from_back=True)


def header(title, username, page_name=None, nav_args=(), _from_back=False):
    """Top navigation bar with Stack-based Back button, quick nav, and notification badge."""
    if page_name and not _from_back:
        engine.record_navigation(page_name, *nav_args)

    bar = ctk.CTkFrame(
        page_frame,
        fg_color=CARD,
        corner_radius=0,
        height=68
    )
    bar.pack(fill="x")
    bar.pack_propagate(False)

    # Left: Back button + Brand
    if engine.nav_stack.size() > 1:
        make_button(
            bar, "⬅ Back", lambda: navigate_back(username),
            color="#EEE9FF", hover="#DED5FF", width=88, height=32, font_size=12
        ).pack(side="left", padx=(18, 6), pady=16)

    ctk.CTkLabel(
        bar,
        text="UniLink",
        text_color=PURPLE,
        font=ctk.CTkFont(size=25, weight="bold")
    ).pack(side="left", padx=(16 if engine.nav_stack.size() <= 1 else 6, 12))

    # Right: Logout + Quick Nav
    make_button(
        bar, "Logout", home_page,
        color=RED, hover=RED_DARK, width=82, height=32, font_size=12
    ).pack(side="right", padx=(6, 18), pady=16)

    unread_count = len(database.get_notifications(username, unread_only=True))
    notif_label = f"Alerts ({unread_count})" if unread_count > 0 else "Alerts"
    notif_color = AMBER if unread_count > 0 else "#EEE9FF"
    notif_hover = "#B45309" if unread_count > 0 else "#DED5FF"

    nav_buttons = [
        (notif_label, lambda: notifications_page(username), notif_color, notif_hover),
        ("Profile", lambda: profile_page(username), "#EEE9FF", "#DED5FF"),
        ("Network", lambda: connections_page(username), "#EEE9FF", "#DED5FF"),
        ("Search", lambda: search_page(username), "#EEE9FF", "#DED5FF"),
        ("Feed", lambda: feed_page(username), "#EEE9FF", "#DED5FF"),
        ("Dashboard", lambda: dashboard_page(username), "#EEE9FF", "#DED5FF"),
    ]

    for label, cmd, col, hov in nav_buttons:
        make_button(
            bar, label, cmd, color=col, hover=hov,
            width=92, height=32, font_size=12
        ).pack(side="right", padx=4, pady=16)

    ctk.CTkLabel(
        page_frame,
        text=title,
        text_color=DARK,
        font=ctk.CTkFont(size=25, weight="bold")
    ).pack(anchor="w", padx=30, pady=(20, 10))


# ==========================================
# HOME PAGE
# ==========================================

def home_page():
    global current_username
    current_username = None
    engine.clear_navigation()

    clear_screen()

    top = ctk.CTkFrame(page_frame, fg_color=CARD, corner_radius=0, height=76)
    top.pack(fill="x")
    top.pack_propagate(False)

    ctk.CTkLabel(
        top,
        text="UniLink",
        text_color=PURPLE,
        font=ctk.CTkFont(size=31, weight="bold")
    ).pack(side="left", padx=35, pady=16)

    ctk.CTkLabel(
        top,
        text="CHANAKYA UNIVERSITY STUDENT NETWORK",
        text_color=MUTED,
        font=ctk.CTkFont(size=11, weight="bold")
    ).pack(side="left", padx=5, pady=24)

    center = ctk.CTkFrame(page_frame, fg_color=BG)
    center.pack(fill="x", pady=70)

    ctk.CTkLabel(
        center,
        text="Connect. Learn. Grow.",
        text_color=DARK,
        font=ctk.CTkFont(size=38, weight="bold")
    ).pack(pady=(15, 10))

    ctk.CTkLabel(
        center,
        text="Your campus. Your community. Your network.",
        text_color=MUTED,
        font=ctk.CTkFont(size=16)
    ).pack(pady=(0, 28))

    make_button(
        center, "Create Account", register_page, width=240, height=48
    ).pack(pady=9)

    make_button(
        center, "Already have an account? Login", login_page,
        color="#EEE9FF", hover="#DED5FF", width=280, height=44
    ).pack(pady=7)


# ==========================================
# AUTHENTICATION LAYOUT
# ==========================================

def auth_layout(title, subtitle):
    clear_screen()

    heading = ctk.CTkFrame(page_frame, fg_color=BG)
    heading.pack(fill="x", padx=30, pady=(28, 8))

    ctk.CTkLabel(
        heading, text=title, text_color=DARK,
        font=ctk.CTkFont(size=28, weight="bold")
    ).pack()

    ctk.CTkLabel(
        heading, text=subtitle, text_color=MUTED,
        font=ctk.CTkFont(size=13)
    ).pack(pady=(4, 0))

    form = make_card(page_frame)
    form.pack(padx=30, pady=16, ipadx=25, ipady=20)
    return form


# ==========================================
# REGISTRATION
# ==========================================

def register_page():
    form = auth_layout("Create your UniLink account", "Join your campus community")

    fields = {}
    labels = [
        ("Full Name", False),
        ("Username", False),
        ("Password", True),
        ("Programme", False),
        ("Year", False),
        ("Skills", False),
        ("Bio", False),
        ("Security Answer", False)
    ]

    for label, secret in labels:
        ctk.CTkLabel(
            form, text=label, text_color=DARK,
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(anchor="w", padx=28, pady=(7, 2))

        entry = ctk.CTkEntry(
            form, width=360, height=36, corner_radius=8,
            show="*" if secret else "",
            placeholder_text="Enter " + label.lower()
        )
        entry.pack(padx=28, pady=(0, 3))
        fields[label] = entry

    ctk.CTkLabel(
        form, text="Choose a Security Question", text_color=DARK,
        font=ctk.CTkFont(size=13, weight="bold")
    ).pack(anchor="w", padx=28, pady=(10, 3))

    questions = [
        "What is your favourite colour?",
        "What is your favourite food?",
        "What is your childhood nickname?",
        "What is your favourite subject?"
    ]
    question_menu = ctk.CTkOptionMenu(form, values=questions, width=360, height=36)
    question_menu.pack(padx=28, pady=(0, 5))

    def register():
        name = fields["Full Name"].get().strip()
        username = fields["Username"].get().strip()
        password = fields["Password"].get()
        programme = fields["Programme"].get().strip()
        year = fields["Year"].get().strip()
        skills = fields["Skills"].get().strip()
        bio = fields["Bio"].get().strip()
        answer = fields["Security Answer"].get().strip()
        question = question_menu.get()

        if not all([name, username, password, programme, year, answer]):
            messagebox.showwarning(
                "Missing details",
                "Fill all required fields, including your security answer."
            )
            return

        if " " in username:
            messagebox.showwarning("Username", "Username cannot contain spaces.")
            return

        if len(password) < 6:
            messagebox.showwarning("Password", "Use at least 6 characters.")
            return

        try:
            success = database.register_user(
                username, password, name, programme, year, bio, skills
            )
            if success:
                database.save_security_question(username, question, answer)
                engine.sync_from_database()
                messagebox.showinfo("Success", "Your account has been created!")
                login_page()
            else:
                messagebox.showerror("Username exists", "Please choose another username.")
        except Exception as error:
            show_error("Registration error", error)

    make_button(form, "Register", register, width=360).pack(padx=28, pady=(18, 8))
    make_button(
        form, "Back to Home", home_page,
        color="#EEE9FF", hover="#DED5FF", width=360
    ).pack(padx=28, pady=(0, 5))


# ==========================================
# LOGIN & FORGOT PASSWORD
# ==========================================

def login_page():
    form = auth_layout("Welcome Back!", "Login to your UniLink account")

    username_entry = ctk.CTkEntry(
        form, placeholder_text="Username", width=360, height=42
    )
    username_entry.pack(pady=10)

    password_entry = ctk.CTkEntry(
        form, placeholder_text="Password", show="*", width=360, height=42
    )
    password_entry.pack(pady=10)

    def login(event=None):
        user = username_entry.get().strip()
        pwd = password_entry.get()

        if not user or not pwd:
            messagebox.showerror("Error", "Please enter username and password.")
            return

        if database.login_user(user, pwd):
            global current_username
            current_username = user
            engine.clear_navigation()
            engine.sync_from_database()
            engine.log_activity(f"Logged in as @{user}")
            dashboard_page(user)
        else:
            messagebox.showerror("Login Failed", "Invalid username or password.")

    password_entry.bind("<Return>", login)

    make_button(form, "Login", login, width=360).pack(pady=12)
    make_button(
        form, "Forgot Password?", forgot_password_page,
        color="#EEE9FF", hover="#DED5FF", width=360
    ).pack(pady=5)
    make_button(form, "Create New Account", register_page, width=360).pack(pady=5)
    make_button(
        form, "Back to Home", home_page, color="#777777", hover="#555555", width=360
    ).pack(pady=5)


def forgot_password_page():
    form = auth_layout("Forgot Password?", "Recover your UniLink account")

    username_entry = ctk.CTkEntry(
        form, placeholder_text="Enter your username", width=360, height=42
    )
    username_entry.pack(pady=10)

    recovery_fields = ctk.CTkFrame(form, fg_color="transparent")
    recovery_fields.pack(fill="x", padx=20, pady=10)

    def find_account():
        username = username_entry.get().strip()
        if not username:
            messagebox.showerror("Error", "Please enter your username.")
            return

        question = database.get_security_question(username)
        if not question:
            messagebox.showerror(
                "Account Not Found",
                "Account not found or no recovery question is configured."
            )
            return

        for widget in recovery_fields.winfo_children():
            widget.destroy()

        ctk.CTkLabel(
            recovery_fields,
            text="Security Question:\n" + question,
            font=ctk.CTkFont(size=14, weight="bold"),
            wraplength=350
        ).pack(pady=10)

        answer_entry = ctk.CTkEntry(
            recovery_fields, placeholder_text="Enter your security answer",
            width=360, height=42
        )
        answer_entry.pack(pady=8)

        new_password = ctk.CTkEntry(
            recovery_fields, placeholder_text="Enter new password",
            show="*", width=360, height=42
        )
        new_password.pack(pady=8)

        confirm_password = ctk.CTkEntry(
            recovery_fields, placeholder_text="Confirm new password",
            show="*", width=360, height=42
        )
        confirm_password.pack(pady=8)

        def reset():
            answer = answer_entry.get().strip()
            new_pwd = new_password.get()
            confirm_pwd = confirm_password.get()

            if not answer or not new_pwd or not confirm_pwd:
                messagebox.showerror("Error", "Please fill all fields.")
                return
            if len(new_pwd) < 6:
                messagebox.showerror("Error", "Password must contain at least 6 characters.")
                return
            if new_pwd != confirm_pwd:
                messagebox.showerror("Error", "Passwords do not match.")
                return
            if not database.verify_security_answer(username, answer):
                messagebox.showerror("Incorrect Answer", "Your security answer is incorrect.")
                return

            if database.reset_password(username, new_pwd):
                messagebox.showinfo("Success", "Password changed successfully!")
                login_page()
            else:
                messagebox.showerror("Error", "Could not reset password.")

        make_button(recovery_fields, "Reset Password", reset, width=360).pack(pady=15)

    make_button(form, "Find Account", find_account, width=360).pack(pady=10)
    make_button(
        form, "Back to Login", login_page, color="#777777", hover="#555555", width=360
    ).pack(pady=10)


# ==========================================
# DASHBOARD
# ==========================================

def dashboard_page(username, _from_back=False):
    clear_screen()
    engine.sync_from_database()
    header("Student Dashboard", username, "dashboard", (username,), _from_back=_from_back)

    user = engine.get_user(username)
    if user is None:
        messagebox.showerror("Error", "Profile not found.")
        home_page()
        return

    stats = engine.get_user_stats(username)

    body = ctk.CTkFrame(page_frame, fg_color=BG)
    body.pack(fill="x", padx=28, pady=(0, 22))

    # Welcome & Profile Card
    profile = make_card(body)
    profile.pack(fill="x", pady=(4, 14))

    ctk.CTkLabel(
        profile,
        text=f"Welcome, {user['name']}! (@{username})",
        text_color=PURPLE,
        font=ctk.CTkFont(size=23, weight="bold")
    ).pack(anchor="w", padx=22, pady=(16, 6))

    ctk.CTkLabel(
        profile,
        text=f"{user['programme'] or 'Programme not set'}  •  Year {user['year'] or '-'}  •  Skills: {user['skills'] or 'Not added'}",
        text_color=DARK,
        font=ctk.CTkFont(size=14),
        wraplength=900,
        justify="left"
    ).pack(anchor="w", padx=22, pady=(0, 6))

    if user["bio"]:
        ctk.CTkLabel(
            profile,
            text=user["bio"],
            text_color=MUTED,
            font=ctk.CTkFont(size=13),
            wraplength=900,
            justify="left"
        ).pack(anchor="w", padx=22, pady=(0, 14))

    # Stats Row
    stats_row = ctk.CTkFrame(body, fg_color=BG)
    stats_row.pack(fill="x", pady=(0, 14))

    stat_items = [
        ("Connections", stats["connections"], PURPLE),
        ("My Posts", stats["posts"], BLUE),
        ("Likes Received", stats["likes_received"], GREEN),
        ("Pending Requests", stats["pending_incoming"], AMBER),
    ]
    for col_idx, (label, val, col) in enumerate(stat_items):
        stats_row.grid_columnconfigure(col_idx, weight=1)
        scard = make_card(stats_row)
        scard.grid(row=0, column=col_idx, padx=6, sticky="ew")
        ctk.CTkLabel(
            scard, text=str(val), text_color=col,
            font=ctk.CTkFont(size=24, weight="bold")
        ).pack(pady=(12, 2))
        ctk.CTkLabel(
            scard, text=label, text_color=MUTED,
            font=ctk.CTkFont(size=12, weight="bold")
        ).pack(pady=(0, 12))

    # Quick Actions Grid
    ctk.CTkLabel(
        body, text="Explore UniLink", text_color=PURPLE,
        font=ctk.CTkFont(size=20, weight="bold")
    ).pack(anchor="w", pady=(6, 10))

    features = ctk.CTkFrame(body, fg_color=BG)
    features.pack(fill="x")

    items = [
        ("My Profile", lambda: profile_page(username)),
        ("Find Students & Posts", lambda: search_page(username)),
        (f"Requests ({stats['pending_incoming']} in / {stats['pending_outgoing']} out)", lambda: requests_page(username)),
        ("Connections & Shortest Path", lambda: connections_page(username)),
        ("Home News Feed", lambda: feed_page(username)),
        ("Create a Post", lambda: create_post_page(username)),
        ("My Network Graph (BFS/DFS)", lambda: network_graph_page(username)),
        (f"Notifications & Activity ({stats['unread_notifications']})", lambda: notifications_page(username)),
    ]

    for index, (label, action) in enumerate(items):
        row, col = divmod(index, 2)
        features.grid_columnconfigure(col, weight=1)
        make_button(
            features, label, action, width=260, height=46
        ).grid(row=row, column=col, padx=8, pady=7, sticky="ew")

    # People You May Know Preview
    suggestions = engine.get_people_you_may_know(username, limit=3)
    if suggestions:
        ctk.CTkLabel(
            body, text="People You May Know (Jaccard Similarity)",
            text_color=PURPLE, font=ctk.CTkFont(size=19, weight="bold")
        ).pack(anchor="w", pady=(18, 8))

        for s in suggestions:
            cand = s["user"]
            scard = make_card(body)
            scard.pack(fill="x", pady=5)

            top_row = ctk.CTkFrame(scard, fg_color=CARD)
            top_row.pack(fill="x", padx=16, pady=10)

            info_col = ctk.CTkFrame(top_row, fg_color=CARD)
            info_col.pack(side="left", fill="x", expand=True)

            ctk.CTkLabel(
                info_col,
                text=f"{cand['name']} (@{cand['username']})",
                text_color=PURPLE,
                font=ctk.CTkFont(size=15, weight="bold")
            ).pack(anchor="w")

            ctk.CTkLabel(
                info_col,
                text=f"{s['mutual_count']} mutual connection(s)  •  Jaccard Score: {s['jaccard_score']}  •  {cand['programme'] or '-'}",
                text_color=MUTED,
                font=ctk.CTkFont(size=12)
            ).pack(anchor="w")

            make_button(
                top_row, "View Profile",
                lambda t=cand["username"]: view_profile_page(username, t),
                color="#EEE9FF", hover="#DED5FF", width=110, height=32, font_size=12
            ).pack(side="right", padx=4)

            def quick_send(target=cand["username"]):
                if engine.send_connection_request(username, target):
                    messagebox.showinfo("Sent", f"Connection request sent to @{target}!")
                    dashboard_page(username, _from_back=True)

            make_button(
                top_row, "Connect", quick_send,
                width=95, height=32, font_size=12
            ).pack(side="right", padx=4)


# ==========================================
# MY PROFILE & VIEW OTHER PROFILE
# ==========================================

def delete_account_flow(username):
    """Require the current user's password and explicit confirmation."""
    global current_username

    password = simpledialog.askstring(
        "Verify your identity",
        "Enter your password to continue with account deletion:",
        show="*",
        parent=app,
    )
    if password is None:
        return
    if not database.login_user(username, password):
        messagebox.showerror("Verification failed", "Incorrect password. Your account was not deleted.")
        return

    confirmed = messagebox.askyesno(
        "Permanently delete account",
        "This permanently deletes your account, profile, posts, likes, comments, replies, "
        "connections and notifications. This cannot be undone.\n\nDelete your account?",
        icon="warning",
        parent=app,
    )
    if not confirmed:
        return

    typed_username = simpledialog.askstring(
        "Final confirmation",
        f"Type your username ({username}) to confirm permanent deletion:",
        parent=app,
    )
    if typed_username is None or typed_username.strip() != username:
        messagebox.showinfo("Deletion cancelled", "The username did not match. Nothing was deleted.")
        return

    try:
        if database.delete_account(username):
            engine.sync_from_database()
            engine.clear_navigation()
            current_username = None
            messagebox.showinfo("Account deleted", "Your UniLink account and associated data have been deleted.")
            home_page()
        else:
            messagebox.showerror("Deletion failed", "The account could not be found. No data was deleted.")
    except Exception as error:
        messagebox.showerror("Deletion failed", f"Your account was not deleted.\n\n{error}")


def profile_page(username, _from_back=False):
    clear_screen()
    engine.sync_from_database()
    header("My Student Profile", username, "profile", (username,), _from_back=_from_back)

    user = engine.get_user(username)
    if user is None:
        messagebox.showerror("Error", "Profile not found.")
        dashboard_page(username)
        return

    connections = engine.graph.get_connections(username)
    my_posts = engine.posts_by_user.get(username) or []

    profile = make_card(page_frame)
    profile.pack(fill="x", padx=30, pady=10)

    ctk.CTkLabel(profile, text="👤", font=ctk.CTkFont(size=44)).pack(pady=(16, 4))
    ctk.CTkLabel(
        profile, text=user["name"], text_color=PURPLE,
        font=ctk.CTkFont(size=25, weight="bold")
    ).pack(pady=2)
    ctk.CTkLabel(
        profile, text="@" + username, text_color=MUTED,
        font=ctk.CTkFont(size=14)
    ).pack(pady=2)

    stats = ctk.CTkFrame(profile, fg_color=BG, corner_radius=12)
    stats.pack(fill="x", padx=25, pady=14)
    ctk.CTkLabel(
        stats,
        text=f"🤝  {len(connections)} Connections   •   📝  {len(my_posts)} Posts",
        text_color=PURPLE, font=ctk.CTkFont(size=16, weight="bold")
    ).pack(pady=10)

    for label, value in [
        ("Programme", user["programme"]),
        ("Year", user["year"]),
        ("Skills", user["skills"]),
        ("Bio", user["bio"]),
    ]:
        detail_card = ctk.CTkFrame(profile, fg_color=SOFT_BG, corner_radius=8)
        detail_card.pack(fill="x", padx=22, pady=4)
        ctk.CTkLabel(
            detail_card, text=f"{label}:  {value or 'Not added'}",
            text_color=DARK, font=ctk.CTkFont(size=14),
            wraplength=850, justify="left"
        ).pack(anchor="w", padx=12, pady=8)

    btn_row = ctk.CTkFrame(profile, fg_color=CARD)
    btn_row.pack(pady=14)
    make_button(
        btn_row, "✏️ Edit Profile", lambda: edit_profile_page(username),
        color=BLUE, hover=BLUE_DARK, width=170
    ).pack(side="left", padx=6)
    make_button(
        btn_row, "Create a New Post", lambda: create_post_page(username), width=170
    ).pack(side="left", padx=6)
    make_button(
        btn_row, "🗑 Delete Account", lambda: delete_account_flow(username),
        color=RED, hover=RED_DARK, width=170
    ).pack(side="left", padx=6)

    ctk.CTkLabel(
        page_frame, text=f"My Posts ({len(my_posts)})",
        text_color=PURPLE, font=ctk.CTkFont(size=21, weight="bold")
    ).pack(anchor="w", padx=32, pady=(16, 8))

    posts_frame = ctk.CTkFrame(page_frame, fg_color=BG)
    posts_frame.pack(fill="x", padx=30, pady=5)
    posts_frame.image_references = []

    if not my_posts:
        ctk.CTkLabel(
            posts_frame, text="You haven't published any posts yet.",
            text_color=MUTED, font=ctk.CTkFont(size=14)
        ).pack(pady=20)

    for post in my_posts:
        _render_post_card(posts_frame, post, username, lambda: profile_page(username, _from_back=True))


def view_profile_page(viewer, target, _from_back=False):
    """View another student's profile, degree of connection, shortest BFS path, and mutuals."""
    if viewer == target:
        profile_page(viewer, _from_back=_from_back)
        return

    clear_screen()
    engine.sync_from_database()
    header(f"Student Profile: @{target}", viewer, "view_profile", (viewer, target), _from_back=_from_back)

    user = engine.get_user(target)
    if not user:
        messagebox.showerror("Error", "Student not found.")
        navigate_back(viewer)
        return

    degree, degree_label, path = engine.get_connection_degree_and_path(viewer, target)
    mutuals = engine.get_mutual_connections(viewer, target)
    status = database.get_connection_status(viewer, target)
    target_posts = engine.posts_by_user.get(target) or []

    card = make_card(page_frame)
    card.pack(fill="x", padx=30, pady=10)

    ctk.CTkLabel(
        card, text=user["name"], text_color=PURPLE,
        font=ctk.CTkFont(size=24, weight="bold")
    ).pack(anchor="w", padx=22, pady=(18, 2))
    ctk.CTkLabel(
        card, text=f"@{target}  •  {degree_label}  •  {engine.graph.degree(target)} Connections",
        text_color=MUTED, font=ctk.CTkFont(size=14, weight="bold")
    ).pack(anchor="w", padx=22, pady=(0, 10))

    # Shortest BFS chain
    if path:
        chain_text = " → ".join(f"@{u}" for u in path)
        path_box = ctk.CTkFrame(card, fg_color=SOFT_BG, corner_radius=10)
        path_box.pack(fill="x", padx=22, pady=6)
        ctk.CTkLabel(
            path_box,
            text=f"Shortest Connection Chain (BFS):  {chain_text}",
            text_color=BLUE, font=ctk.CTkFont(size=13, weight="bold"),
            wraplength=850, justify="left"
        ).pack(anchor="w", padx=12, pady=8)

    # Mutual connections
    mutual_names = ", ".join(f"{m['name']} (@{m['username']})" for m in mutuals) if mutuals else "None"
    mut_box = ctk.CTkFrame(card, fg_color=SOFT_BG, corner_radius=10)
    mut_box.pack(fill="x", padx=22, pady=6)
    ctk.CTkLabel(
        mut_box,
        text=f"Mutual Connections ({len(mutuals)}):  {mutual_names}",
        text_color=DARK, font=ctk.CTkFont(size=13),
        wraplength=850, justify="left"
    ).pack(anchor="w", padx=12, pady=8)

    for label, value in [
        ("Programme", user["programme"]),
        ("Year", user["year"]),
        ("Skills", user["skills"]),
        ("Bio", user["bio"]),
    ]:
        ctk.CTkLabel(
            card, text=f"{label}:  {value or 'Not added'}",
            text_color=DARK, font=ctk.CTkFont(size=14),
            wraplength=850, justify="left"
        ).pack(anchor="w", padx=24, pady=3)

    # Connection action buttons
    act_row = ctk.CTkFrame(card, fg_color=CARD)
    act_row.pack(anchor="w", padx=22, pady=(12, 18))

    if status == "none":
        def do_send():
            if engine.send_connection_request(viewer, target):
                messagebox.showinfo("Sent", f"Connection request sent to @{target}!")
                view_profile_page(viewer, target, _from_back=True)
        make_button(act_row, "Send Connection Request", do_send, width=210).pack(side="left")
    elif status == "pending_sent":
        def do_cancel():
            if engine.cancel_connection_request(viewer, target):
                messagebox.showinfo("Cancelled", "Pending request cancelled.")
                view_profile_page(viewer, target, _from_back=True)
        make_button(
            act_row, "Cancel Pending Request", do_cancel,
            color=AMBER, hover="#B45309", width=210
        ).pack(side="left")
    elif status == "pending_received":
        def do_accept():
            if engine.respond_connection_request(target, viewer, "accepted"):
                messagebox.showinfo("Connected", f"You are now connected with @{target}!")
                view_profile_page(viewer, target, _from_back=True)
        make_button(
            act_row, "Accept Request", do_accept,
            color=GREEN, hover=GREEN_DARK, width=160
        ).pack(side="left")
    elif status == "accepted":
        def do_remove():
            if messagebox.askyesno("Remove", f"Remove @{target} from connections?"):
                if engine.remove_connection_with_undo(viewer, target):
                    messagebox.showinfo("Removed", f"Removed @{target}. You can undo this on the Connections page.")
                    view_profile_page(viewer, target, _from_back=True)
        make_button(
            act_row, "Remove Connection", do_remove,
            color=RED, hover=RED_DARK, width=180
        ).pack(side="left")

    ctk.CTkLabel(
        page_frame, text=f"{user['name']}'s Posts ({len(target_posts)})",
        text_color=PURPLE, font=ctk.CTkFont(size=20, weight="bold")
    ).pack(anchor="w", padx=32, pady=(14, 6))

    posts_frame = ctk.CTkFrame(page_frame, fg_color=BG)
    posts_frame.pack(fill="x", padx=30, pady=5)
    posts_frame.image_references = []

    if not target_posts:
        ctk.CTkLabel(
            posts_frame, text="No posts from this student yet.",
            text_color=MUTED, font=ctk.CTkFont(size=14)
        ).pack(pady=15)

    for post in target_posts:
        _render_post_card(posts_frame, post, viewer, lambda: view_profile_page(viewer, target, _from_back=True))


# ==========================================
# EDIT PROFILE PAGE
# ==========================================

def edit_profile_page(username, _from_back=False):
    clear_screen()
    user = engine.get_user(username)
    if not user:
        messagebox.showerror("Error", "Student profile not found.")
        dashboard_page(username)
        return

    header("Edit Profile", username, "edit_profile", (username,), _from_back=_from_back)

    card = make_card(page_frame)
    card.pack(padx=30, pady=10, fill="x")

    ctk.CTkLabel(card, text="Full Name", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=20, pady=(15, 3))
    name_entry = ctk.CTkEntry(card, width=400)
    name_entry.pack(padx=20, pady=5, fill="x")
    name_entry.insert(0, user["name"] or "")

    ctk.CTkLabel(card, text="Programme", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=20, pady=(10, 3))
    programme_entry = ctk.CTkEntry(card, width=400)
    programme_entry.pack(padx=20, pady=5, fill="x")
    programme_entry.insert(0, user["programme"] or "")

    ctk.CTkLabel(card, text="Year", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=20, pady=(10, 3))
    year_entry = ctk.CTkEntry(card, width=400)
    year_entry.pack(padx=20, pady=5, fill="x")
    year_entry.insert(0, user["year"] or "")

    ctk.CTkLabel(card, text="Skills", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=20, pady=(10, 3))
    skills_entry = ctk.CTkEntry(card, width=400)
    skills_entry.pack(padx=20, pady=5, fill="x")
    skills_entry.insert(0, user["skills"] or "")

    ctk.CTkLabel(card, text="About Me", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=20, pady=(10, 3))
    bio_text = ctk.CTkTextbox(card, height=100)
    bio_text.pack(padx=20, pady=(5, 16), fill="x")
    bio_text.insert("1.0", user["bio"] or "")

    def save_profile():
        new_name = name_entry.get().strip()
        if not new_name:
            messagebox.showwarning("Missing Name", "Please enter your name.")
            return

        success = database.update_student(
            username,
            new_name,
            programme_entry.get().strip(),
            year_entry.get().strip(),
            bio_text.get("1.0", "end").strip(),
            skills_entry.get().strip()
        )
        if success:
            engine.sync_from_database()
            engine.log_activity("Updated profile details")
            messagebox.showinfo("Success", "Your profile has been updated!")
            profile_page(username)
        else:
            messagebox.showerror("Error", "Could not update your profile.")

    make_button(page_frame, "💾 Save Changes", save_profile, width=200).pack(pady=14)


# ==========================================
# SEARCH STUDENTS (TRIE) & POSTS
# ==========================================

def search_page(username, _from_back=False):
    clear_screen()
    engine.sync_from_database()
    header("Search UniLink", username, "search", (username,), _from_back=_from_back)

    mode_var = ctk.StringVar(value="Students (Trie Prefix)")

    mode_seg = ctk.CTkSegmentedButton(
        page_frame,
        values=["Students (Trie Prefix)", "Posts (Keyword)"],
        variable=mode_var,
        selected_color=PURPLE,
        selected_hover_color=PURPLE_DARK
    )
    mode_seg.pack(anchor="w", padx=30, pady=(0, 10))

    search_bar = ctk.CTkFrame(page_frame, fg_color=BG)
    search_bar.pack(fill="x", padx=30, pady=(0, 6))

    search_entry = ctk.CTkEntry(
        search_bar, height=40,
        placeholder_text="Start typing a student name, @username, or post keyword..."
    )
    search_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))

    # Recent Searches Row (DoublyLinkedList)
    recent = engine.get_recent_searches()
    if recent:
        rec_bar = ctk.CTkFrame(page_frame, fg_color=BG)
        rec_bar.pack(fill="x", padx=30, pady=(0, 6))
        ctk.CTkLabel(
            rec_bar, text="Recent:", text_color=MUTED,
            font=ctk.CTkFont(size=12, weight="bold")
        ).pack(side="left", padx=(0, 6))
        for kw in recent[:5]:
            make_button(
                rec_bar, kw,
                lambda q=kw: (search_entry.delete(0, "end"), search_entry.insert(0, q), run_search(record=False)),
                color="#EEE9FF", hover="#DED5FF", width=80, height=26, font_size=11
            ).pack(side="left", padx=3)

    results = ctk.CTkFrame(page_frame, fg_color=BG)
    results.pack(fill="x", padx=30, pady=8)
    results.image_references = []

    def render_student_results(students):
        if not students:
            ctk.CTkLabel(
                results, text="No matching students found.",
                text_color=MUTED, font=ctk.CTkFont(size=14)
            ).pack(pady=24)
            return

        for cand in students:
            other = cand["username"]
            _, degree_label, path = engine.get_connection_degree_and_path(username, other)
            mutuals = engine.get_mutual_connections(username, other)
            status = database.get_connection_status(username, other)

            item = make_card(results)
            item.pack(fill="x", padx=4, pady=6)

            ctk.CTkLabel(
                item, text=f"{cand['name']} (@{other})",
                text_color=PURPLE, font=ctk.CTkFont(size=16, weight="bold")
            ).pack(anchor="w", padx=16, pady=(12, 2))

            ctk.CTkLabel(
                item,
                text=f"{cand['programme'] or '-'}  •  Year {cand['year'] or '-'}  •  {degree_label}  •  {len(mutuals)} mutual(s)",
                text_color=MUTED, font=ctk.CTkFont(size=12)
            ).pack(anchor="w", padx=16, pady=2)

            if cand["skills"]:
                ctk.CTkLabel(
                    item, text=f"Skills: {cand['skills']}",
                    text_color=DARK, font=ctk.CTkFont(size=12)
                ).pack(anchor="w", padx=16, pady=2)

            btn_bar = ctk.CTkFrame(item, fg_color=CARD)
            btn_bar.pack(anchor="e", padx=14, pady=(4, 12))

            make_button(
                btn_bar, "View Profile",
                lambda t=other: view_profile_page(username, t),
                color="#EEE9FF", hover="#DED5FF", width=115, height=32, font_size=12
            ).pack(side="left", padx=4)

            if path:
                make_button(
                    btn_bar, "Shortest Path",
                    lambda p=path, d=degree_label: messagebox.showinfo(
                        "Shortest Connection Chain",
                        f"Degree: {d}\nPath: {' → '.join('@' + u for u in p)}"
                    ),
                    color=BLUE, hover=BLUE_DARK, width=120, height=32, font_size=12
                ).pack(side="left", padx=4)

            if status == "none":
                def send_req(t=other):
                    if engine.send_connection_request(username, t):
                        messagebox.showinfo("Success", f"Connection request sent to @{t}!")
                        run_search(record=False)
                make_button(
                    btn_bar, "Send Request", send_req,
                    width=125, height=32, font_size=12
                ).pack(side="left", padx=4)
            elif status == "pending_sent":
                def cancel_req(t=other):
                    if engine.cancel_connection_request(username, t):
                        messagebox.showinfo("Cancelled", f"Cancelled request to @{t}.")
                        run_search(record=False)
                make_button(
                    btn_bar, "Cancel Request", cancel_req,
                    color=AMBER, hover="#B45309", width=130, height=32, font_size=12
                ).pack(side="left", padx=4)
            elif status == "accepted":
                ctk.CTkLabel(
                    btn_bar, text="✓ Connected", text_color=GREEN,
                    font=ctk.CTkFont(size=12, weight="bold")
                ).pack(side="left", padx=8)

    def run_search(event=None, record=True):
        for widget in results.winfo_children():
            widget.destroy()

        keyword = search_entry.get().strip()
        if not keyword:
            ctk.CTkLabel(
                results,
                text="Type a name or username above for instant Trie prefix suggestions.",
                text_color=MUTED, font=ctk.CTkFont(size=14)
            ).pack(pady=24)
            return

        if record:
            engine.record_search(keyword)

        if mode_var.get().startswith("Students"):
            students = engine.search_users_prefix(keyword, exclude_username=username)
            render_student_results(students)
        else:
            posts = engine.search_posts(keyword, current_user=username, scope="all")
            if not posts:
                ctk.CTkLabel(
                    results, text="No matching posts found.",
                    text_color=MUTED, font=ctk.CTkFont(size=14)
                ).pack(pady=24)
            for post in posts:
                _render_post_card(results, post, username, lambda: run_search(record=False))

    # Live as-you-type prefix search using Trie
    search_entry.bind("<KeyRelease>", lambda e: run_search(record=False))
    search_entry.bind("<Return>", lambda e: run_search(record=True))

    make_button(search_bar, "Search", lambda: run_search(record=True), width=110).pack(side="right")
    run_search(record=False)


# ==========================================
# INCOMING & OUTGOING REQUESTS (FIFO QUEUE)
# ==========================================

def requests_page(username, _from_back=False):
    clear_screen()
    engine.sync_from_database()
    header("Connection Requests", username, "requests", (username,), _from_back=_from_back)

    req_queue = engine.get_incoming_requests_queue(username)
    outgoing = database.get_outgoing_requests(username)

    ctk.CTkLabel(
        page_frame,
        text=f"Incoming Requests (FIFO Queue: {req_queue.size()})",
        text_color=PURPLE, font=ctk.CTkFont(size=19, weight="bold")
    ).pack(anchor="w", padx=32, pady=(8, 6))

    in_frame = ctk.CTkFrame(page_frame, fg_color=BG)
    in_frame.pack(fill="x", padx=30, pady=4)

    if req_queue.is_empty():
        ctk.CTkLabel(
            in_frame, text="No incoming pending requests.",
            text_color=MUTED, font=ctk.CTkFont(size=14)
        ).pack(pady=16)

    while not req_queue.is_empty():
        req = req_queue.dequeue()
        sender = req["sender"]

        item = make_card(in_frame)
        item.pack(fill="x", padx=4, pady=6)

        ctk.CTkLabel(
            item, text=f"{req['name']} (@{sender})",
            text_color=PURPLE, font=ctk.CTkFont(size=16, weight="bold")
        ).pack(anchor="w", padx=16, pady=(12, 2))
        ctk.CTkLabel(
            item, text=f"{req['programme'] or '-'}  •  Year {req['year'] or '-'}",
            text_color=MUTED
        ).pack(anchor="w", padx=16, pady=2)

        actions = ctk.CTkFrame(item, fg_color=CARD)
        actions.pack(anchor="e", padx=12, pady=(4, 12))

        def accept(other=sender):
            if engine.respond_connection_request(other, username, "accepted"):
                messagebox.showinfo("Success", f"You are now connected with @{other}!")
                requests_page(username, _from_back=True)

        def reject(other=sender):
            if engine.respond_connection_request(other, username, "rejected"):
                messagebox.showinfo("Done", "Request rejected.")
                requests_page(username, _from_back=True)

        make_button(actions, "View Profile", lambda t=sender: view_profile_page(username, t),
                    color="#EEE9FF", hover="#DED5FF", width=110, height=34).pack(side="left", padx=4)
        make_button(actions, "Accept", accept, color=GREEN, hover=GREEN_DARK, width=95, height=34).pack(side="left", padx=4)
        make_button(actions, "Reject", reject, color=RED, hover=RED_DARK, width=95, height=34).pack(side="left", padx=4)

    # Outgoing Requests (Cancel support)
    ctk.CTkLabel(
        page_frame,
        text=f"Outgoing Pending Requests ({len(outgoing)})",
        text_color=PURPLE, font=ctk.CTkFont(size=19, weight="bold")
    ).pack(anchor="w", padx=32, pady=(20, 6))

    out_frame = ctk.CTkFrame(page_frame, fg_color=BG)
    out_frame.pack(fill="x", padx=30, pady=(4, 20))

    if not outgoing:
        ctk.CTkLabel(
            out_frame, text="No outgoing pending requests.",
            text_color=MUTED, font=ctk.CTkFont(size=14)
        ).pack(pady=16)

    for receiver, name, programme, year in outgoing:
        item = make_card(out_frame)
        item.pack(fill="x", padx=4, pady=6)

        ctk.CTkLabel(
            item, text=f"{name} (@{receiver})",
            text_color=PURPLE, font=ctk.CTkFont(size=16, weight="bold")
        ).pack(anchor="w", padx=16, pady=(12, 2))
        ctk.CTkLabel(
            item, text=f"{programme or '-'}  •  Year {year or '-'}  •  Pending",
            text_color=MUTED
        ).pack(anchor="w", padx=16, pady=2)

        def cancel(other=receiver):
            if engine.cancel_connection_request(username, other):
                messagebox.showinfo("Cancelled", f"Cancelled request to @{other}.")
                requests_page(username, _from_back=True)

        make_button(
            item, "Cancel Request", cancel,
            color=AMBER, hover="#B45309", width=150, height=34
        ).pack(anchor="e", padx=14, pady=(4, 12))


# ==========================================
# CONNECTIONS, PEOPLE YOU MAY KNOW, SHORTEST PATH & COMMUNITIES
# ==========================================

def connections_page(username, _from_back=False):
    clear_screen()
    engine.sync_from_database()
    header("Connections & Networking", username, "connections", (username,), _from_back=_from_back)

    # Undo Banner if Undo Stack has an action
    if not engine.undo_stack.is_empty():
        undo_bar = make_card(page_frame, fg=SOFT_BG)
        undo_bar.pack(fill="x", padx=30, pady=(0, 10))
        ctk.CTkLabel(
            undo_bar, text="Undo Stack available: Restore your last removed connection",
            text_color=DARK, font=ctk.CTkFont(size=13, weight="bold")
        ).pack(side="left", padx=16, pady=10)

        def do_undo():
            ok, msg = engine.undo_last_action()
            messagebox.showinfo("Undo", msg)
            connections_page(username, _from_back=True)

        make_button(undo_bar, "↩ Undo Last Removal", do_undo, color=BLUE, hover=BLUE_DARK, width=180, height=32).pack(side="right", padx=14, pady=8)

    # 1. My Connections
    conns = engine.graph.get_connections(username)
    ctk.CTkLabel(
        page_frame, text=f"My Connections ({len(conns)})",
        text_color=PURPLE, font=ctk.CTkFont(size=19, weight="bold")
    ).pack(anchor="w", padx=32, pady=(8, 6))

    conn_frame = ctk.CTkFrame(page_frame, fg_color=BG)
    conn_frame.pack(fill="x", padx=30, pady=4)

    if not conns:
        ctk.CTkLabel(
            conn_frame, text="You have no connections yet. Search students or check recommendations below!",
            text_color=MUTED, font=ctk.CTkFont(size=14)
        ).pack(pady=16)

    for other in conns:
        u = engine.get_user(other)
        if not u:
            continue
        mutuals = engine.get_mutual_connections(username, other)
        item = make_card(conn_frame)
        item.pack(fill="x", padx=4, pady=6)

        ctk.CTkLabel(
            item, text=f"{u['name']} (@{other})",
            text_color=PURPLE, font=ctk.CTkFont(size=16, weight="bold")
        ).pack(anchor="w", padx=16, pady=(12, 2))
        ctk.CTkLabel(
            item,
            text=f"{u['programme'] or '-'}  •  Year {u['year'] or '-'}  •  {len(mutuals)} mutual connection(s)",
            text_color=MUTED
        ).pack(anchor="w", padx=16, pady=2)

        btn_row = ctk.CTkFrame(item, fg_color=CARD)
        btn_row.pack(anchor="e", padx=14, pady=(4, 12))
        make_button(
            btn_row, "View Profile", lambda t=other: view_profile_page(username, t),
            color="#EEE9FF", hover="#DED5FF", width=115, height=34
        ).pack(side="left", padx=4)

        def remove(other_u=other):
            if messagebox.askyesno("Remove Connection", f"Remove @{other_u} from your connections?"):
                if engine.remove_connection_with_undo(username, other_u):
                    messagebox.showinfo("Removed", f"@{other_u} removed. Use Undo above if needed.")
                    connections_page(username, _from_back=True)

        make_button(
            btn_row, "Remove", remove, color=RED, hover=RED_DARK, width=105, height=34
        ).pack(side="left", padx=4)

    # 2. Shortest Path & Degree Finder (BFS)
    ctk.CTkLabel(
        page_frame, text="Degree of Connection & Shortest Chain (BFS)",
        text_color=PURPLE, font=ctk.CTkFont(size=19, weight="bold")
    ).pack(anchor="w", padx=32, pady=(18, 6))

    path_card = make_card(page_frame)
    path_card.pack(fill="x", padx=30, pady=4)

    other_users = [u for u in sorted(engine.users_table.keys()) if u != username]
    if other_users:
        target_var = ctk.StringVar(value=other_users[0])
        row = ctk.CTkFrame(path_card, fg_color=CARD)
        row.pack(fill="x", padx=16, pady=12)

        ctk.CTkLabel(row, text="Select Student:", font=ctk.CTkFont(size=13, weight="bold")).pack(side="left", padx=(0, 8))
        ctk.CTkOptionMenu(row, values=other_users, variable=target_var, width=200).pack(side="left", padx=4)

        path_result = ctk.CTkLabel(
            path_card, text="Click 'Find Shortest Chain' to compute BFS degree and path.",
            text_color=DARK, font=ctk.CTkFont(size=13), wraplength=850
        )
        path_result.pack(anchor="w", padx=16, pady=(0, 12))

        def compute_path():
            target = target_var.get()
            deg, label, path = engine.get_connection_degree_and_path(username, target)
            if path:
                path_result.configure(
                    text=f"Result: {label}  |  Shortest Chain: {' → '.join('@' + u for u in path)}",
                    text_color=GREEN
                )
            else:
                path_result.configure(
                    text=f"Result: No connection path exists between @{username} and @{target}.",
                    text_color=RED
                )

        make_button(row, "Find Shortest Chain", compute_path, color=BLUE, hover=BLUE_DARK, width=170, height=34).pack(side="left", padx=8)

    # 3. People You May Know
    suggestions = engine.get_people_you_may_know(username, limit=6)
    ctk.CTkLabel(
        page_frame, text="People You May Know (Jaccard Similarity + MaxHeap)",
        text_color=PURPLE, font=ctk.CTkFont(size=19, weight="bold")
    ).pack(anchor="w", padx=32, pady=(18, 6))

    sug_frame = ctk.CTkFrame(page_frame, fg_color=BG)
    sug_frame.pack(fill="x", padx=30, pady=4)

    if not suggestions:
        ctk.CTkLabel(
            sug_frame, text="No new recommendations right now. Connect with more peers!",
            text_color=MUTED, font=ctk.CTkFont(size=14)
        ).pack(pady=12)

    for s in suggestions:
        cand = s["user"]
        item = make_card(sug_frame)
        item.pack(fill="x", padx=4, pady=5)
        ctk.CTkLabel(
            item, text=f"{cand['name']} (@{cand['username']})",
            text_color=PURPLE, font=ctk.CTkFont(size=15, weight="bold")
        ).pack(anchor="w", padx=16, pady=(10, 2))
        ctk.CTkLabel(
            item,
            text=f"Mutuals ({s['mutual_count']}): {', '.join('@' + m for m in s['mutual_friends'])}  •  Jaccard: {s['jaccard_score']}",
            text_color=MUTED, wraplength=850
        ).pack(anchor="w", padx=16, pady=2)

        def send_sug(t=cand["username"]):
            if engine.send_connection_request(username, t):
                messagebox.showinfo("Sent", f"Request sent to @{t}!")
                connections_page(username, _from_back=True)

        make_button(item, "Send Request", send_sug, width=140, height=32).pack(anchor="e", padx=14, pady=(4, 10))

    # 4. Campus Communities (DFS Connected Components)
    communities = engine.get_communities()
    ctk.CTkLabel(
        page_frame, text=f"Campus Network Communities ({len(communities)} clusters via DFS)",
        text_color=PURPLE, font=ctk.CTkFont(size=19, weight="bold")
    ).pack(anchor="w", padx=32, pady=(18, 6))

    comm_frame = ctk.CTkFrame(page_frame, fg_color=BG)
    comm_frame.pack(fill="x", padx=30, pady=(4, 24))
    for idx, group in enumerate(communities, start=1):
        c_card = make_card(comm_frame)
        c_card.pack(fill="x", padx=4, pady=4)
        names = ", ".join(f"{m['name']} (@{m['username']})" for m in group)
        ctk.CTkLabel(
            c_card, text=f"Community #{idx} ({len(group)} student{'s' if len(group) != 1 else ''}):  {names}",
            text_color=DARK, font=ctk.CTkFont(size=13), wraplength=880, justify="left"
        ).pack(anchor="w", padx=16, pady=10)


# ==========================================
# CREATE & EDIT POST
# ==========================================

def create_post_page(username, _from_back=False):
    clear_screen()
    header("Create a New Post", username, "create_post", (username,), _from_back=_from_back)

    body = ctk.CTkFrame(page_frame, fg_color=BG)
    body.pack(fill="x", padx=35, pady=10)

    ctk.CTkLabel(
        body, text="Share a project or technical idea with your campus!",
        text_color=DARK, font=ctk.CTkFont(size=18, weight="bold")
    ).pack(anchor="w", pady=(10, 8))

    post_box = ctk.CTkTextbox(
        body, height=170, corner_radius=12, border_width=1,
        border_color="#DED6F5", font=ctk.CTkFont(size=14)
    )
    post_box.pack(fill="x", pady=5)

    selected_image = {"path": None}
    image_status = ctk.CTkLabel(
        body, text="No photo selected", text_color=MUTED, font=ctk.CTkFont(size=13)
    )
    image_status.pack(anchor="w", pady=(10, 5))

    def choose_photo():
        file_path = filedialog.askopenfilename(
            title="Choose a photo",
            filetypes=[("Image files", "*.jpg *.jpeg *.png *.bmp *.gif *.webp"), ("All files", "*.*")]
        )
        if not file_path:
            return
        try:
            with Image.open(file_path) as img:
                img.verify()
            selected_image["path"] = file_path
            image_status.configure(text="Selected: " + os.path.basename(file_path), text_color=GREEN)
        except Exception as error:
            selected_image["path"] = None
            messagebox.showerror("Invalid photo", "Could not open this image.\n" + str(error))

    make_button(
        body, "Choose Photo from PC", choose_photo,
        color=BLUE, hover=BLUE_DARK, width=220, height=40
    ).pack(anchor="w", pady=8)

    def publish():
        content = post_box.get("1.0", "end").strip()
        image_path = selected_image["path"]
        if not content and not image_path:
            messagebox.showwarning("Empty post", "Write a caption or select a photo.")
            return

        media_path = None
        media_type = None
        try:
            if image_path:
                os.makedirs(MEDIA_DIR, exist_ok=True)
                ext = os.path.splitext(image_path)[1].lower()
                filename = str(uuid.uuid4()) + ext
                dest = os.path.join(MEDIA_DIR, filename)
                shutil.copy2(image_path, dest)
                # Store a portable project-relative path in SQLite.
                media_path = os.path.join("media", filename).replace("\\", "/")
                media_type = "image"

            if database.create_post(username, content, media_type, media_path):
                engine.sync_from_database()
                engine.log_activity("Published a new post")
                messagebox.showinfo("Published", "Your post has been published!")
                feed_page(username)
            else:
                messagebox.showerror("Error", "Could not publish your post.")
        except Exception as error:
            show_error("Publish error", error)

    make_button(body, "Publish Post", publish, width=200, height=44).pack(anchor="w", pady=(14, 8))


def edit_post_page(username, post_id, _from_back=False):
    clear_screen()
    engine.sync_from_database()
    header("Edit Post", username, "edit_post", (username, post_id), _from_back=_from_back)

    post = engine.posts_table.get(post_id)
    if not post or post["username"] != username:
        messagebox.showerror("Error", "Post not found or permission denied.")
        navigate_back(username)
        return

    body = ctk.CTkFrame(page_frame, fg_color=BG)
    body.pack(fill="x", padx=35, pady=10)

    post_box = ctk.CTkTextbox(
        body, height=180, corner_radius=12, border_width=1,
        border_color="#DED6F5", font=ctk.CTkFont(size=14)
    )
    post_box.pack(fill="x", pady=10)
    post_box.insert("1.0", post["content"])

    def save_edit():
        new_text = post_box.get("1.0", "end").strip()
        if not new_text:
            messagebox.showwarning("Empty", "Post content cannot be empty.")
            return
        if database.edit_post(post_id, username, new_text):
            engine.sync_from_database()
            engine.log_activity(f"Edited post #{post_id}")
            messagebox.showinfo("Updated", "Post updated successfully!")
            feed_page(username)
        else:
            messagebox.showerror("Error", "Could not update post.")

    make_button(body, "💾 Save Post", save_edit, width=200, height=42).pack(anchor="w", pady=10)


# ==========================================
# NEWS FEED (HEAP-MERGED & TRENDING)
# ==========================================

def _render_post_card(parent_frame, post, username, refresh_callback):
    post_id = post["post_id"]
    post_username = post["username"]
    name = post["name"]
    content = post["content"]
    created_at = post["created_at"]
    media_type = post["media_type"]
    media_path = post["media_path"]

    item = make_card(parent_frame)
    item.pack(fill="x", padx=5, pady=9)

    top_row = ctk.CTkFrame(item, fg_color=CARD)
    top_row.pack(fill="x", padx=18, pady=(14, 4))

    ctk.CTkLabel(
        top_row, text=f"👤 {name} (@{post_username})",
        text_color=PURPLE, font=ctk.CTkFont(size=16, weight="bold")
    ).pack(side="left")

    ctk.CTkLabel(
        top_row, text=str(created_at),
        text_color=MUTED, font=ctk.CTkFont(size=11)
    ).pack(side="right")

    if content:
        ctk.CTkLabel(
            item, text=content, text_color=DARK,
            font=ctk.CTkFont(size=14), justify="left",
            wraplength=850, anchor="w"
        ).pack(fill="x", padx=18, pady=(4, 10))

    if media_type == "image" and media_path:
        try:
            resolved_media_path = resolve_media_path(media_path)
            if resolved_media_path and os.path.exists(resolved_media_path):
                photo = Image.open(resolved_media_path)
                photo.thumbnail((680, 460))
                photo_display = ctk.CTkImage(light_image=photo, dark_image=photo, size=photo.size)
                ctk.CTkLabel(item, text="", image=photo_display).pack(padx=15, pady=(4, 12))
                parent_frame.image_references.append(photo_display)
            else:
                ctk.CTkLabel(item, text="Photo file could not be found. Please upload the photo again.", text_color=RED).pack(anchor="w", padx=18, pady=6)
        except Exception as error:
            ctk.CTkLabel(item, text="Could not display photo: " + str(error), text_color=RED).pack(anchor="w", padx=18, pady=6)

    # Action bar
    action_bar = ctk.CTkFrame(item, fg_color=CARD)
    action_bar.pack(fill="x", padx=15, pady=(4, 6))

    like_count = database.get_like_count(post_id)
    already_liked = database.has_liked(post_id, username)
    like_text = "❤️ Liked" if already_liked else "🤍 Like"

    def like_post(pid=post_id):
        engine.toggle_like_post(pid, username)
        refresh_callback()

    make_button(
        action_bar, like_text, like_post,
        color=RED if already_liked else "#EEE9FF",
        hover="#F5DCE2" if already_liked else "#DED5FF",
        width=110, height=34
    ).pack(side="left", padx=4)

    ctk.CTkLabel(
        action_bar, text=f"{like_count} Likes",
        text_color=MUTED, font=ctk.CTkFont(size=12, weight="bold")
    ).pack(side="left", padx=8)

    def share_post(c=content, n=name):
        share_text = f"UniLink post by {n}\n\n{c or 'Shared a photo on UniLink.'}"
        app.clipboard_clear()
        app.clipboard_append(share_text)
        messagebox.showinfo("Copied", "Post content copied to clipboard!")

    make_button(
        action_bar, "🔗 Share", share_post,
        color=BLUE, hover=BLUE_DARK, width=100, height=34
    ).pack(side="right", padx=4)

    if post_username == username:
        def delete_own(pid=post_id):
            if messagebox.askyesno("Delete post", "Delete this post permanently?"):
                if database.delete_post(pid, username):
                    engine.sync_from_database()
                    engine.log_activity(f"Deleted post #{pid}")
                    refresh_callback()

        make_button(
            action_bar, "🗑 Delete", delete_own,
            color=RED, hover=RED_DARK, width=95, height=34
        ).pack(side="right", padx=4)

        make_button(
            action_bar, "✏️ Edit", lambda pid=post_id: edit_post_page(username, pid),
            color="#EEE9FF", hover="#DED5FF", width=85, height=34
        ).pack(side="right", padx=4)

    # Threaded Comments Section
    comment_section = ctk.CTkFrame(item, fg_color=SOFT_BG, corner_radius=10)
    comment_section.pack(fill="x", padx=15, pady=(4, 12))

    ctk.CTkLabel(
        comment_section, text="💬 Comments", text_color=PURPLE,
        font=ctk.CTkFont(size=13, weight="bold")
    ).pack(anchor="w", padx=12, pady=(8, 4))

    reply_target = {"parent_id": None}
    reply_banner = ctk.CTkLabel(
        comment_section, text="", text_color=BLUE, font=ctk.CTkFont(size=11, weight="bold")
    )

    comment_entry = ctk.CTkEntry(comment_section, height=34, placeholder_text="Write a comment...")
    comment_entry.pack(fill="x", padx=12, pady=4)

    def submit_comment(pid=post_id, entry=comment_entry):
        txt = entry.get().strip()
        if not txt:
            messagebox.showwarning("Empty comment", "Please write something first.")
            return
        if engine.add_post_comment(pid, username, txt, parent_comment_id=reply_target["parent_id"]):
            refresh_callback()

    make_button(
        comment_section, "Post Comment", submit_comment, width=130, height=30, font_size=12
    ).pack(anchor="e", padx=12, pady=4)

    comments = database.get_comments_threaded(post_id)
    if not comments:
        ctk.CTkLabel(
            comment_section, text="No comments yet. Be the first!",
            text_color=MUTED, font=ctk.CTkFont(size=12)
        ).pack(anchor="w", padx=12, pady=6)
    else:
        top_comments = [c for c in comments if c[5] is None]
        replies_map = {}
        for c in comments:
            if c[5] is not None:
                replies_map.setdefault(c[5], []).append(c)

        for cid, cuser, cname, ctext, ctime, _ in top_comments:
            c_row = ctk.CTkFrame(comment_section, fg_color=SOFT_BG)
            c_row.pack(fill="x", padx=12, pady=3)
            ctk.CTkLabel(
                c_row, text=f"{cname} (@{cuser})  •  {ctime}",
                text_color=PURPLE, font=ctk.CTkFont(size=12, weight="bold")
            ).pack(anchor="w")
            ctk.CTkLabel(
                c_row, text=ctext, text_color=DARK,
                font=ctk.CTkFont(size=13), wraplength=800, justify="left"
            ).pack(anchor="w")

            def set_reply(target_cid=cid, target_user=cuser):
                reply_target["parent_id"] = target_cid
                reply_banner.configure(text=f"Replying to @{target_user} (type below & click Post Comment)")
                reply_banner.pack(anchor="w", padx=12, before=comment_entry)

            comment_actions = ctk.CTkFrame(c_row, fg_color="transparent")
            comment_actions.pack(anchor="w", pady=(2, 4))
            make_button(
                comment_actions, "Reply", set_reply,
                color="#EEE9FF", hover="#DED5FF", width=65, height=22, font_size=11
            ).pack(side="left", padx=(0, 6))

            if cuser == username:
                def delete_own_comment(target_cid=cid):
                    if messagebox.askyesno(
                        "Delete comment",
                        "Delete this comment and all replies in its thread?",
                        parent=app,
                    ):
                        if database.delete_comment(target_cid, username):
                            engine.sync_from_database()
                            refresh_callback()
                        else:
                            messagebox.showerror("Delete failed", "This comment could not be deleted.")

                make_button(
                    comment_actions, "🗑 Delete", delete_own_comment,
                    color=RED, hover=RED_DARK, width=78, height=22, font_size=11
                ).pack(side="left")

            for r_id, r_user, r_name, r_text, r_time, _ in replies_map.get(cid, []):
                r_box = ctk.CTkFrame(comment_section, fg_color="#EFEAFE", corner_radius=8)
                r_box.pack(fill="x", padx=(34, 14), pady=2)
                ctk.CTkLabel(
                    r_box, text=f"↳ {r_name} (@{r_user})  •  {r_time}",
                    text_color=BLUE, font=ctk.CTkFont(size=11, weight="bold")
                ).pack(anchor="w", padx=10, pady=(4, 0))
                ctk.CTkLabel(
                    r_box, text=r_text, text_color=DARK,
                    font=ctk.CTkFont(size=12), wraplength=760, justify="left"
                ).pack(anchor="w", padx=10, pady=(0, 4))
                if r_user == username:
                    def delete_own_reply(target_rid=r_id):
                        if messagebox.askyesno(
                            "Delete reply", "Delete this reply permanently?", parent=app
                        ):
                            if database.delete_comment(target_rid, username):
                                engine.sync_from_database()
                                refresh_callback()
                            else:
                                messagebox.showerror("Delete failed", "This reply could not be deleted.")

                    make_button(
                        r_box, "🗑 Delete", delete_own_reply,
                        color=RED, hover=RED_DARK, width=78, height=22, font_size=11
                    ).pack(anchor="w", padx=10, pady=(0, 6))


def feed_page(username, filter_mode="connections", sort_mode="newest", _from_back=False):
    clear_screen()
    engine.sync_from_database()
    header("UniLink Home Feed", username, "feed", (username, filter_mode, sort_mode), _from_back=_from_back)

    controls = ctk.CTkFrame(page_frame, fg_color=BG)
    controls.pack(fill="x", padx=30, pady=(0, 10))

    make_button(
        controls, "Create Post", lambda: create_post_page(username), width=130
    ).pack(side="left", padx=(0, 8))

    filter_map = {
        "My Network": "connections",
        "My Posts": "mine",
        "All Campus": "all"
    }
    rev_filter = {v: k for k, v in filter_map.items()}
    filter_var = ctk.StringVar(value=rev_filter.get(filter_mode, "My Network"))

    sort_map = {
        "Newest (Heap Merge)": "newest",
        "Trending (Engagement)": "trending"
    }
    rev_sort = {v: k for k, v in sort_map.items()}
    sort_var = ctk.StringVar(value=rev_sort.get(sort_mode, "Newest (Heap Merge)"))

    def on_change(_=None):
        feed_page(
            username,
            filter_mode=filter_map[filter_var.get()],
            sort_mode=sort_map[sort_var.get()],
            _from_back=True
        )

    ctk.CTkOptionMenu(
        controls, values=list(filter_map.keys()), variable=filter_var,
        command=on_change, width=150
    ).pack(side="left", padx=6)

    ctk.CTkOptionMenu(
        controls, values=list(sort_map.keys()), variable=sort_var,
        command=on_change, width=185
    ).pack(side="left", padx=6)

    # Trending highlight banner
    trending = engine.get_trending_posts(username, limit=1)
    if trending and sort_mode == "newest":
        top_t = trending[0]
        t_card = make_card(page_frame, fg=SOFT_BG)
        t_card.pack(fill="x", padx=30, pady=(0, 8))
        ctk.CTkLabel(
            t_card,
            text=f"🔥 Trending in Your Network: {top_t['name']} (@{top_t['username']}) — {top_t['like_count']} likes, {top_t['comment_count']} comments",
            text_color=PURPLE, font=ctk.CTkFont(size=13, weight="bold"), wraplength=880
        ).pack(anchor="w", padx=16, pady=8)

    feed = ctk.CTkFrame(page_frame, fg_color=BG)
    feed.pack(fill="x", padx=30, pady=5)
    feed.image_references = []

    posts = engine.get_home_feed(username, filter_mode=filter_mode, sort_mode=sort_mode)

    if not posts:
        ctk.CTkLabel(
            feed,
            text="No posts in this feed yet. Connect with classmates or switch filter to 'All Campus'!",
            text_color=MUTED, font=ctk.CTkFont(size=15)
        ).pack(pady=35)

    for post in posts:
        _render_post_card(
            feed, post, username,
            lambda: feed_page(username, filter_mode, sort_mode, _from_back=True)
        )


# ==========================================
# NOTIFICATIONS (FIFO QUEUE) & ACTIVITY HISTORY (DOUBLY LINKED LIST)
# ==========================================

def notifications_page(username, _from_back=False):
    clear_screen()
    engine.sync_from_database()
    header("Notifications & Activity", username, "notifications", (username,), _from_back=_from_back)

    notif_queue = engine.get_notifications_queue(username, unread_only=False)

    top_bar = ctk.CTkFrame(page_frame, fg_color=BG)
    top_bar.pack(fill="x", padx=30, pady=(0, 8))

    ctk.CTkLabel(
        top_bar, text=f"Notifications Queue ({notif_queue.size()} total)",
        text_color=PURPLE, font=ctk.CTkFont(size=19, weight="bold")
    ).pack(side="left")

    def mark_read():
        database.mark_notifications_read(username)
        notifications_page(username, _from_back=True)

    make_button(
        top_bar, "Mark All as Read", mark_read,
        color=BLUE, hover=BLUE_DARK, width=150, height=34
    ).pack(side="right")

    n_frame = ctk.CTkFrame(page_frame, fg_color=BG)
    n_frame.pack(fill="x", padx=30, pady=4)

    if notif_queue.is_empty():
        ctk.CTkLabel(
            n_frame, text="No notifications yet.",
            text_color=MUTED, font=ctk.CTkFont(size=14)
        ).pack(pady=16)

    # Display newest notifications first while preserving FIFO dequeue processing
    items_list = []
    while not notif_queue.is_empty():
        items_list.append(notif_queue.dequeue())
    for n in reversed(items_list):
        card = make_card(n_frame, fg=CARD if n["is_read"] else SOFT_BG)
        card.pack(fill="x", padx=4, pady=4)
        badge = "● UNREAD" if not n["is_read"] else "Read"
        ctk.CTkLabel(
            card, text=f"[{badge}]  {n['message']}",
            text_color=DARK, font=ctk.CTkFont(size=13, weight="normal" if n["is_read"] else "bold"),
            wraplength=850, justify="left"
        ).pack(anchor="w", padx=16, pady=(10, 2))
        ctk.CTkLabel(
            card, text=n["created_at"], text_color=MUTED, font=ctk.CTkFont(size=11)
        ).pack(anchor="w", padx=16, pady=(0, 8))

    # Activity History (DoublyLinkedList)
    ctk.CTkLabel(
        page_frame, text="Session Activity History (Doubly Linked List)",
        text_color=PURPLE, font=ctk.CTkFont(size=19, weight="bold")
    ).pack(anchor="w", padx=32, pady=(18, 6))

    act_card = make_card(page_frame)
    act_card.pack(fill="x", padx=30, pady=(4, 24))

    history = engine.get_activity_history()
    if not history:
        ctk.CTkLabel(act_card, text="No activity recorded this session.", text_color=MUTED).pack(pady=14)
    else:
        for entry in history[:15]:
            ctk.CTkLabel(
                act_card, text="•  " + entry, text_color=DARK,
                font=ctk.CTkFont(size=13)
            ).pack(anchor="w", padx=16, pady=4)


# ==========================================
# MY NETWORK GRAPH PAGE (USING graph.py)
# ==========================================

def network_graph_page(username, _from_back=False):
    clear_screen()
    engine.sync_from_database()
    header("My Network Graph (BFS, DFS & Shortest Path)", username, "network_graph", (username,), _from_back=_from_back)

    students = sorted(engine.users_table.keys())
    if not students:
        ctk.CTkLabel(page_frame, text="No students registered yet.", text_color=MUTED).pack(pady=30)
        return

    edges = database.get_all_accepted_connections()

    info = make_card(page_frame)
    info.pack(fill="x", padx=30, pady=8)
    ctk.CTkLabel(
        info,
        text=f"Students (Vertices): {len(students)}     |     Accepted Connections (Edges): {len(edges)}",
        text_color=PURPLE, font=ctk.CTkFont(size=15, weight="bold")
    ).pack(pady=10)

    graph_canvas = Canvas(
        page_frame, width=880, height=390, bg="#FFFFFF",
        highlightthickness=1, highlightbackground=BORDER
    )
    graph_canvas.pack(fill="x", padx=30, pady=8)

    result_label = ctk.CTkLabel(
        page_frame, text="Choose BFS, DFS, or Shortest Path to explore your network.",
        text_color=DARK, font=ctk.CTkFont(size=14, weight="bold"), wraplength=880
    )
    result_label.pack(pady=5)

    positions = {}
    canvas_width, canvas_height = 880, 390
    center_x, center_y = canvas_width / 2, canvas_height / 2
    radius = min(canvas_width, canvas_height) * 0.36
    total = len(students)

    for index, uname in enumerate(students):
        if total == 1:
            x, y = center_x, center_y
        else:
            angle = (2 * math.pi * index / total) - math.pi / 2
            x = center_x + radius * math.cos(angle)
            y = center_y + radius * math.sin(angle)
        positions[uname] = (x, y)

    current_order = []
    current_parent = {}
    highlight_path_edges = set()

    def draw_graph():
        graph_canvas.delete("all")
        visited = set(current_order)

        for sender, receiver in edges:
            if sender not in positions or receiver not in positions:
                continue
            x1, y1 = positions[sender]
            x2, y2 = positions[receiver]

            is_path_edge = (sender, receiver) in highlight_path_edges or (receiver, sender) in highlight_path_edges
            is_traversal_edge = (
                current_parent.get(sender) == receiver
                or current_parent.get(receiver) == sender
            )

            if is_path_edge:
                line_color, line_width = BLUE, 5
            elif is_traversal_edge:
                line_color, line_width = PURPLE, 4
            else:
                line_color, line_width = "#C9C3D9", 2

            graph_canvas.create_line(x1, y1, x2, y2, fill=line_color, width=line_width)

        for uname in students:
            u = engine.get_user(uname)
            x, y = positions[uname]

            if uname == username:
                fill_color = PURPLE
            elif uname in visited:
                fill_color = GREEN
            else:
                fill_color = "#B9A9EF"

            graph_canvas.create_oval(
                x - 29, y - 29, x + 29, y + 29,
                fill=fill_color, outline="#FFFFFF", width=3
            )

            display_name = u["name"] if u else uname
            if len(display_name) > 13:
                display_name = display_name[:11] + "..."

            graph_canvas.create_text(
                x, y, text=display_name, fill="white",
                font=("Arial", 8, "bold"), width=55
            )
            graph_canvas.create_text(
                x, y + 42, text="@" + uname, fill=DARK, font=("Arial", 8)
            )

    draw_graph()

    def run_bfs():
        nonlocal current_order, current_parent, highlight_path_edges
        highlight_path_edges = set()
        current_order, current_parent = engine.graph.bfs_with_parents(username)
        draw_graph()
        result_label.configure(text="BFS Traversal: " + " → ".join(current_order))

    def run_dfs():
        nonlocal current_order, current_parent, highlight_path_edges
        highlight_path_edges = set()
        current_order, current_parent = engine.graph.dfs_with_parents(username)
        draw_graph()
        result_label.configure(text="DFS Traversal: " + " → ".join(current_order))

    def reset_graph():
        nonlocal current_order, current_parent, highlight_path_edges
        current_order, current_parent, highlight_path_edges = [], {}, set()
        draw_graph()
        result_label.configure(text="Choose BFS, DFS, or Shortest Path to explore your network.")

    controls = ctk.CTkFrame(page_frame, fg_color=BG)
    controls.pack(pady=8)

    make_button(controls, "Run BFS", run_bfs, width=130).pack(side="left", padx=5)
    make_button(controls, "Run DFS", run_dfs, color=GREEN, hover=GREEN_DARK, width=130).pack(side="left", padx=5)
    make_button(controls, "Reset Graph", reset_graph, color="#8B829F", hover="#716982", width=130).pack(side="left", padx=5)

    other_students = [u for u in students if u != username]
    if other_students:
        path_bar = ctk.CTkFrame(page_frame, fg_color=BG)
        path_bar.pack(pady=(4, 18))
        target_var = ctk.StringVar(value=other_students[0])
        ctk.CTkOptionMenu(path_bar, values=other_students, variable=target_var, width=170).pack(side="left", padx=6)

        def show_shortest():
            nonlocal current_order, current_parent, highlight_path_edges
            target = target_var.get()
            deg, label, path = engine.get_connection_degree_and_path(username, target)
            if path:
                current_order = path
                current_parent = {}
                highlight_path_edges = {(path[i], path[i + 1]) for i in range(len(path) - 1)}
                draw_graph()
                result_label.configure(text=f"Shortest Path ({label}): " + " → ".join(path))
            else:
                reset_graph()
                result_label.configure(text=f"No path between @{username} and @{target}.")

        make_button(path_bar, "Highlight Shortest Path", show_shortest, color=BLUE, hover=BLUE_DARK, width=190).pack(side="left", padx=6)


# ==========================================
# START APPLICATION
# ==========================================

register_pages()

if __name__ == "__main__":
    home_page()
    app.mainloop()

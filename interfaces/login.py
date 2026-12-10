
import os
import sys
import customtkinter as ctk
from tkinter import messagebox
from PIL import Image

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from database.auth import authenticate_user, save_verified_email
from services.otp_service import request_otp, verify_otp
from interfaces.dashboard import DashboardApp


ctk.set_appearance_mode("light")

ORANGE = "#FF9C54"
DARK_BURGUNDY = "#4F0002"
BURGUNDY = "#720019"
RED = "#CF4146"
WHITE = "#FFFFFF"
LIGHT_BG = "#FFF8F4"
GREY = "#806C6C"
LIGHT_ORANGE = "#FFF0E7"


class LoginApp(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title("StockLink DZ | Connexion")
        self.geometry("1250x750")
        self.minsize(950, 650)
        self.configure(fg_color=LIGHT_BG)

        self.dashboard = None

        self.original_image = None
        self.background_image = None
        self.image_label = None

        self.current_user = None
        self.pending_email = None
        self.email_needs_saving = False

        self.create_interface()
        self.protocol("WM_DELETE_WINDOW", self.close_application)

        self.after(150, self.maximize_window)

    def maximize_window(self):
        try:
            self.state("zoomed")
        except Exception:
            self.attributes("-fullscreen", True)

    # --------------------------------------------------
    # MAIN INTERFACE
    # --------------------------------------------------

    def create_interface(self):

        self.left_frame = ctk.CTkFrame(
            self,
            fg_color=DARK_BURGUNDY,
            corner_radius=0,
            width=480
        )

        self.left_frame.pack(side="left", fill="both")
        self.left_frame.pack_propagate(False)

        image_path = os.path.join(
            BASE_DIR, "assets", "stocklink_login.png"
        )

        if os.path.exists(image_path):

            self.original_image = Image.open(image_path).convert("RGB")

            self.image_label = ctk.CTkLabel(
                self.left_frame,
                text=""
            )

            self.image_label.pack(fill="both", expand=True)

            self.left_frame.bind(
                "<Configure>",
                self.resize_background
            )

            self.after(200, self.resize_background)

        else:

            ctk.CTkLabel(
                self.left_frame,
                text=(
                    "StockLink DZ\n\n✚\n\n"
                    "Gestion intelligente\n"
                    "des stocks hospitaliers"
                ),
                font=("Arial", 25, "bold"),
                text_color=WHITE
            ).pack(expand=True)

        self.right_frame = ctk.CTkFrame(
            self,
            fg_color=LIGHT_BG,
            corner_radius=0
        )

        self.right_frame.pack(
            side="right",
            fill="both",
            expand=True
        )

        self.show_login_form()

    def resize_background(self, event=None):

        if self.original_image is None or self.image_label is None:
            return

        width = self.left_frame.winfo_width()
        height = self.left_frame.winfo_height()

        if width < 10 or height < 10:
            return

        self.background_image = ctk.CTkImage(
            light_image=self.original_image,
            dark_image=self.original_image,
            size=(width, height)
        )

        self.image_label.configure(
            image=self.background_image
        )

    def clear_right_frame(self):

        for widget in self.right_frame.winfo_children():
            widget.destroy()

    def create_card(self, height=620):

        form = ctk.CTkFrame(
            self.right_frame,
            fg_color=WHITE,
            corner_radius=20,
            width=440,
            height=height,
            border_width=1,
            border_color="#F0D6CF"
        )

        form.place(
            relx=0.5,
            rely=0.48,
            anchor="center"
        )

        form.pack_propagate(False)

        return form

    def add_logo(self, form):

        logo_frame = ctk.CTkFrame(
            form,
            fg_color=LIGHT_ORANGE,
            width=70,
            height=70,
            corner_radius=20
        )

        logo_frame.pack(pady=(22, 8))
        logo_frame.pack_propagate(False)

        ctk.CTkLabel(
            logo_frame,
            text="✚",
            font=("Arial", 40, "bold"),
            text_color=BURGUNDY
        ).pack(expand=True)

    def add_footer(self):

        ctk.CTkLabel(
            self.right_frame,
            text="StockLink DZ  •  Gestion hospitalière intelligente",
            font=("Arial", 11),
            text_color=GREY
        ).place(
            relx=0.5,
            rely=0.96,
            anchor="center"
        )

    def add_title(self, form, title, subtitle):

        ctk.CTkLabel(
            form,
            text=title,
            font=("Arial", 27, "bold"),
            text_color=DARK_BURGUNDY
        ).pack(pady=5)

        ctk.CTkLabel(
            form,
            text=subtitle,
            font=("Arial", 13),
            text_color=GREY,
            wraplength=350
        ).pack(pady=(0, 15))

        ctk.CTkFrame(
            form,
            fg_color=ORANGE,
            height=3,
            width=90,
            corner_radius=5
        ).pack(pady=(0, 20))

    def add_message_label(self, form):

        self.message_label = ctk.CTkLabel(
            form,
            text="",
            font=("Arial", 12),
            text_color=RED,
            wraplength=350
        )

        self.message_label.pack(pady=8)

    # --------------------------------------------------
    # STEP 1: USERNAME AND PASSWORD
    # --------------------------------------------------

    def show_login_form(self):

        self.clear_right_frame()

        form = self.create_card(620)

        self.add_logo(form)

        self.add_title(
            form,
            "Bienvenue !",
            "Connectez-vous à votre espace"
        )

        ctk.CTkLabel(
            form,
            text="Nom d'utilisateur",
            font=("Arial", 13, "bold"),
            text_color=DARK_BURGUNDY,
            anchor="w"
        ).pack(fill="x", padx=40)

        self.username_entry = ctk.CTkEntry(
            form,
            height=45,
            corner_radius=12,
            placeholder_text="Entrez votre nom d'utilisateur",
            fg_color=LIGHT_BG,
            border_color="#E9C9C2",
            text_color=DARK_BURGUNDY,
            font=("Arial", 13)
        )

        self.username_entry.pack(
            fill="x",
            padx=40,
            pady=(7, 15)
        )

        ctk.CTkLabel(
            form,
            text="Mot de passe",
            font=("Arial", 13, "bold"),
            text_color=DARK_BURGUNDY,
            anchor="w"
        ).pack(fill="x", padx=40)

        self.password_entry = ctk.CTkEntry(
            form,
            height=45,
            corner_radius=12,
            placeholder_text="Entrez votre mot de passe",
            show="*",
            fg_color=LIGHT_BG,
            border_color="#E9C9C2",
            text_color=DARK_BURGUNDY,
            font=("Arial", 13)
        )

        self.password_entry.pack(
            fill="x",
            padx=40,
            pady=(7, 8)
        )

        self.show_password = ctk.BooleanVar(value=False)

        ctk.CTkCheckBox(
            form,
            text="Afficher le mot de passe",
            variable=self.show_password,
            command=self.toggle_password,
            font=("Arial", 12),
            text_color=GREY,
            fg_color=BURGUNDY,
            hover_color=RED,
            checkbox_width=18,
            checkbox_height=18
        ).pack(anchor="w", padx=40, pady=5)

        self.add_message_label(form)

        self.login_button = ctk.CTkButton(
            form,
            text="Se connecter   →",
            height=48,
            corner_radius=12,
            fg_color=BURGUNDY,
            hover_color=DARK_BURGUNDY,
            text_color=WHITE,
            font=("Arial", 15, "bold"),
            command=self.login
        )

        self.login_button.pack(
            fill="x",
            padx=40,
            pady=(8, 15)
        )

        ctk.CTkLabel(
            form,
            text="Ensemble pour une santé mieux organisée",
            font=("Arial", 11, "italic"),
            text_color=BURGUNDY
        ).pack(pady=5)

        self.username_entry.focus()
        self.username_entry.bind(
            "<Return>",
            lambda event: self.password_entry.focus()
        )

        self.password_entry.bind(
            "<Return>",
            lambda event: self.login()
        )

        self.add_footer()

    def toggle_password(self):

        self.password_entry.configure(
            show="" if self.show_password.get() else "*"
        )

    def login(self):

        username = self.username_entry.get().strip()
        password = self.password_entry.get()

        if not username or not password:

            self.message_label.configure(
                text="Veuillez remplir tous les champs.",
                text_color=RED
            )

            return

        self.login_button.configure(state="disabled")

        self.message_label.configure(
            text="Vérification...",
            text_color=GREY
        )

        self.update_idletasks()

        try:

            user = authenticate_user(username, password)

        except Exception as e:

            print("Erreur authentification :", e)

            messagebox.showerror(
                "Erreur",
                f"Une erreur est survenue :\n{e}",
                parent=self
            )

            user = None

        finally:

            self.login_button.configure(state="normal")

        if not user:

            self.message_label.configure(
                text="Identifiants incorrects.",
                text_color=RED
            )

            return

        self.current_user = user

        registered_email = user.get("email")
        email_verified = user.get("email_verified")

        # Existing verified email: send OTP automatically.
        if registered_email and email_verified:

            self.pending_email = registered_email
            self.email_needs_saving = False

            self.send_otp_to_email(registered_email)

        else:

            # First login: ask the user for their personal email.
            self.email_needs_saving = True
            self.show_email_form()

    # --------------------------------------------------
    # STEP 2: EMAIL ADDRESS
    # --------------------------------------------------

    def show_email_form(self):

        self.clear_right_frame()

        form = self.create_card(570)

        self.add_logo(form)

        self.add_title(
            form,
            "Email Verification",
            "Enter your personal email address to receive a verification code."
        )

        ctk.CTkLabel(
            form,
            text="Adresse e-mail",
            font=("Arial", 13, "bold"),
            text_color=DARK_BURGUNDY,
            anchor="w"
        ).pack(fill="x", padx=40)

        self.email_entry = ctk.CTkEntry(
            form,
            height=48,
            corner_radius=12,
            placeholder_text="example@gmail.com",
            fg_color=LIGHT_BG,
            border_color="#E9C9C2",
            text_color=DARK_BURGUNDY,
            font=("Arial", 13)
        )

        self.email_entry.pack(
            fill="x",
            padx=40,
            pady=(8, 12)
        )

        ctk.CTkLabel(
            form,
            text=(
                "A six-digit verification code will be sent "
                "to this address."
            ),
            font=("Arial", 12),
            text_color=GREY,
            wraplength=340
        ).pack(pady=8)

        self.add_message_label(form)

        ctk.CTkButton(
            form,
            text="Send verification code  →",
            height=48,
            corner_radius=12,
            fg_color=BURGUNDY,
            hover_color=DARK_BURGUNDY,
            text_color=WHITE,
            font=("Arial", 14, "bold"),
            command=self.submit_email
        ).pack(
            fill="x",
            padx=40,
            pady=(12, 10)
        )

        ctk.CTkButton(
            form,
            text="Back to login",
            height=38,
            fg_color="transparent",
            hover_color=LIGHT_ORANGE,
            text_color=BURGUNDY,
            command=self.back_to_login
        ).pack(pady=5)

        self.email_entry.focus()
        self.email_entry.bind(
            "<Return>",
            lambda event: self.submit_email()
        )

        self.add_footer()

    def submit_email(self):

        email = self.email_entry.get().strip().lower()

        if not email or "@" not in email or "." not in email:

            self.message_label.configure(
                text="Veuillez saisir une adresse e-mail valide.",
                text_color=RED
            )

            return

        self.email_needs_saving = True
        self.pending_email = email

        self.send_otp_to_email(email)

    # --------------------------------------------------
    # SEND OTP
    # --------------------------------------------------

    def send_otp_to_email(self, email):

        self.clear_right_frame()

        form = self.create_card(450)

        self.add_logo(form)

        self.add_title(
            form,
            "Sending verification code",
            f"We are sending a code to:\n{email}"
        )

        ctk.CTkLabel(
            form,
            text="Please wait...",
            font=("Arial", 14),
            text_color=GREY
        ).pack(pady=15)

        self.add_footer()
        self.update_idletasks()

        try:

            success, message = request_otp(
                self.current_user["id"],
                email
            )

        except Exception as e:

            print("Erreur envoi OTP :", e)

            success = False
            message = "Impossible d'envoyer le code de vérification."

        if success:

            self.show_otp_form()

        else:

            self.show_email_form()

            self.email_entry.insert(0, email)

            self.message_label.configure(
                text=message,
                text_color=RED
            )

    # --------------------------------------------------
    # STEP 3: OTP VERIFICATION
    # --------------------------------------------------

    def show_otp_form(self):

        self.clear_right_frame()

        form = self.create_card(590)

        self.add_logo(form)

        self.add_title(
            form,
            "Verify your email",
            f"We sent a six-digit code to:\n{self.pending_email}"
        )

        ctk.CTkLabel(
            form,
            text="Verification code",
            font=("Arial", 13, "bold"),
            text_color=DARK_BURGUNDY,
            anchor="w"
        ).pack(fill="x", padx=40)

        self.otp_entry = ctk.CTkEntry(
            form,
            height=55,
            corner_radius=12,
            placeholder_text="000000",
            fg_color=LIGHT_BG,
            border_color="#E9C9C2",
            text_color=DARK_BURGUNDY,
            font=("Arial", 22, "bold"),
            justify="center"
        )

        self.otp_entry.pack(
            fill="x",
            padx=40,
            pady=(8, 12)
        )

        ctk.CTkLabel(
            form,
            text="The verification code expires in 5 minutes.",
            font=("Arial", 12),
            text_color=GREY
        ).pack(pady=5)

        self.add_message_label(form)

        ctk.CTkButton(
            form,
            text="Verify code  →",
            height=48,
            corner_radius=12,
            fg_color=BURGUNDY,
            hover_color=DARK_BURGUNDY,
            text_color=WHITE,
            font=("Arial", 14, "bold"),
            command=self.verify_code
        ).pack(
            fill="x",
            padx=40,
            pady=(12, 8)
        )

        ctk.CTkButton(
            form,
            text="Resend code",
            height=38,
            fg_color="transparent",
            hover_color=LIGHT_ORANGE,
            text_color=BURGUNDY,
            command=self.resend_code
        ).pack(pady=3)

        ctk.CTkButton(
            form,
            text="Use another email address",
            height=38,
            fg_color="transparent",
            hover_color=LIGHT_ORANGE,
            text_color=BURGUNDY,
            command=self.show_email_form
        ).pack(pady=3)

        self.otp_entry.focus()
        self.otp_entry.bind(
            "<Return>",
            lambda event: self.verify_code()
        )

        self.add_footer()

    def verify_code(self):

        code = self.otp_entry.get().strip()

        if not code:

            self.message_label.configure(
                text="Veuillez saisir le code reçu.",
                text_color=RED
            )

            return

        self.message_label.configure(
            text="Vérification du code...",
            text_color=GREY
        )

        self.update_idletasks()

        try:

            success, message, verified_email = verify_otp(
                self.current_user["id"],
                code
            )

        except Exception as e:

            print("Erreur vérification OTP :", e)

            success = False
            message = "Une erreur est survenue."
            verified_email = None

        if not success:

            self.message_label.configure(
                text=message,
                text_color=RED
            )

            return

        # Save or update the email only after OTP verification.
        if self.email_needs_saving:

            saved, save_message = save_verified_email(
                self.current_user["id"],
                verified_email
            )

            if not saved:

                self.message_label.configure(
                    text=save_message,
                    text_color=RED
                )

                return

            self.current_user["email"] = verified_email
            self.current_user["email_verified"] = True

        self.open_dashboard(self.current_user)

    def resend_code(self):

        self.send_otp_to_email(self.pending_email)

    # --------------------------------------------------
    # NAVIGATION
    # --------------------------------------------------

    def back_to_login(self):

        self.current_user = None
        self.pending_email = None
        self.email_needs_saving = False

        self.show_login_form()

    def open_dashboard(self, user):

        try:

            self.dashboard = DashboardApp(
                self,
                user,
                on_logout=self.return_to_login
            )

            self.withdraw()
            self.dashboard.lift()

        except Exception as e:

            print("Erreur ouverture dashboard :", e)

            messagebox.showerror(
                "Erreur",
                f"Impossible d'ouvrir le tableau de bord :\n{e}",
                parent=self
            )

            if self.dashboard is not None:

                try:
                    self.dashboard.destroy()
                except Exception:
                    pass

            self.dashboard = None
            self.deiconify()

    def return_to_login(self):

        self.dashboard = None
        self.current_user = None
        self.pending_email = None
        self.email_needs_saving = False

        self.deiconify()
        self.maximize_window()
        self.lift()

        self.show_login_form()

    def close_application(self):

        if self.dashboard is not None:

            try:
                self.dashboard.destroy()
            except Exception:
                pass

        self.destroy()


if __name__ == "__main__":

    app = LoginApp()
    app.mainloop()

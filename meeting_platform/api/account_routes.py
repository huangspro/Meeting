# Features: Provides email verification, password reset, and password change pages.

"""Account security browser routes."""

from flask import (
    Flask,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from meeting_platform.api.web_helpers import get_services, session_member_id
from meeting_platform.domain.entities import Member
from meeting_platform.domain.enums import VerificationPurpose
from meeting_platform.domain.errors import DomainError


def _pending_registration() -> dict[str, str] | None:
    """Returns pending registration data stored in the signed session."""

    value: object = session.get("pending_registration")
    if not isinstance(value, dict):
        return None
    expected: tuple[str, ...] = ("username", "display_name", "email", "password_hash")
    if any(not isinstance(value.get(key), str) for key in expected):
        return None
    return {key: str(value[key]) for key in expected}


def _registration_form() -> dict[str, str]:
    """Returns submitted registration text fields."""

    return {
        key: request.form.get(key, "").strip()
        for key in ("username", "display_name", "email")
    }


def register_account_routes(app: Flask) -> None:
    """Registers OTP and password management routes."""

    @app.get("/register")
    def register_page() -> object:
        """Shows the initial registration form."""

        if session_member_id() is not None:
            return redirect(url_for("index"))
        return render_template(
            "auth.html",
            mode="register",
            error="",
            form={},
            registration_mode=current_app.config["REGISTRATION_MODE"],
        )

    @app.post("/register")
    def register_form() -> object:
        """Validates registration details and sends an email code."""

        form: dict[str, str] = _registration_form()
        password: str = request.form.get("password", "")
        if current_app.config["REGISTRATION_MODE"] == 2:
            try:
                member: Member = get_services().auth.register(
                    form["username"],
                    form["display_name"],
                    form["email"],
                    password,
                )
            except DomainError as error:
                return (
                    render_template(
                        "auth.html",
                        mode="register",
                        error=str(error),
                        form=form,
                        registration_mode=2,
                    ),
                    400,
                )
            session.clear()
            session["member_id"] = member.id
            flash("账号已创建。", "success")
            return redirect(url_for("index"))
        try:
            password_hash: str = get_services().auth.prepare_registration(
                form["username"], form["display_name"], form["email"], password
            )
        except DomainError as error:
            return (
                render_template(
                    "auth.html",
                    mode="register",
                    error=str(error),
                    form=form,
                    registration_mode=1,
                ),
                400,
            )
        # Keep only the password hash and validated profile in the signed session.
        session["pending_registration"] = {
            **form,
            "password_hash": password_hash,
        }
        flash("验证码已发送到邮箱，请在 10 分钟内完成验证。", "success")
        return redirect(url_for("register_verify_page"))

    @app.get("/register/verify")
    def register_verify_page() -> object:
        """Shows the registration code form."""

        if current_app.config["REGISTRATION_MODE"] != 1:
            return redirect(url_for("register_page"))
        pending: dict[str, str] | None = _pending_registration()
        if pending is None:
            return redirect(url_for("register_page"))
        return render_template(
            "account_action.html",
            mode="verify_register",
            email=pending["email"],
            error="",
            form_action=url_for("register_verify_form"),
            resend_action=url_for("register_code_resend"),
        )

    @app.post("/register/verify")
    def register_verify_form() -> object:
        """Verifies the code and creates the account."""

        if current_app.config["REGISTRATION_MODE"] != 1:
            return redirect(url_for("register_page"))
        pending: dict[str, str] | None = _pending_registration()
        if pending is None:
            return redirect(url_for("register_page"))
        try:
            member: Member = get_services().auth.complete_registration(
                pending["username"],
                pending["display_name"],
                pending["email"],
                pending["password_hash"],
                request.form.get("code", ""),
            )
        except DomainError as error:
            return (
                render_template(
                    "account_action.html",
                    mode="verify_register",
                    email=pending["email"],
                    error=str(error),
                    form_action=url_for("register_verify_form"),
                    resend_action=url_for("register_code_resend"),
                ),
                400,
            )
        # Replace pending data with the authenticated member session.
        session.clear()
        session["member_id"] = member.id
        flash("邮箱验证成功，账号已创建。", "success")
        return redirect(url_for("index"))

    @app.post("/register/verify/resend")
    def register_code_resend() -> object:
        """Sends another registration code."""

        if current_app.config["REGISTRATION_MODE"] != 1:
            return redirect(url_for("register_page"))
        pending: dict[str, str] | None = _pending_registration()
        if pending is None:
            return redirect(url_for("register_page"))
        try:
            get_services().auth.resend_code(
                pending["email"], VerificationPurpose.REGISTER
            )
        except DomainError as error:
            flash(str(error), "error")
        else:
            flash("新的验证码已发送。", "success")
        return redirect(url_for("register_verify_page"))

    @app.get("/forgot-password")
    def forgot_password_page() -> object:
        """Shows the forgot-password email form."""

        return render_template("auth.html", mode="forgot", error="", form={})

    @app.post("/forgot-password")
    def forgot_password_form() -> object:
        """Sends a password reset code."""

        email: str = request.form.get("email", "").strip()
        try:
            get_services().auth.request_password_reset(email)
        except DomainError as error:
            return (
                render_template(
                    "auth.html",
                    mode="forgot",
                    error=str(error),
                    form={"email": email},
                ),
                400,
            )
        # Limit the reset form to the email that received the code.
        session["reset_email"] = email.lower()
        flash("重置密码验证码已发送。", "success")
        return redirect(url_for("reset_password_page"))

    @app.get("/reset-password")
    def reset_password_page() -> object:
        """Shows the reset code and new password form."""

        email: str = str(session.get("reset_email", "")).strip()
        if not email:
            return redirect(url_for("forgot_password_page"))
        return render_template(
            "account_action.html",
            mode="reset_password",
            email=email,
            error="",
            form_action=url_for("reset_password_form"),
            resend_action=url_for("reset_code_resend"),
        )

    @app.post("/reset-password")
    def reset_password_form() -> object:
        """Verifies the code and saves the new password."""

        email: str = str(session.get("reset_email", "")).strip()
        if not email:
            return redirect(url_for("forgot_password_page"))
        new_password: str = request.form.get("new_password", "")
        confirm_password: str = request.form.get("confirm_password", "")
        error: str = ""
        # Reject mismatched password confirmation before consuming the code.
        if new_password != confirm_password:
            error = "两次输入的密码不一致。"
        else:
            try:
                get_services().auth.reset_password(
                    email, request.form.get("code", ""), new_password
                )
            except DomainError as domain_error:
                error = str(domain_error)
        if error:
            return (
                render_template(
                    "account_action.html",
                    mode="reset_password",
                    email=email,
                    error=error,
                    form_action=url_for("reset_password_form"),
                    resend_action=url_for("reset_code_resend"),
                ),
                400,
            )
        # Clear reset context after the password is saved.
        session.pop("reset_email", None)
        flash("密码已重置，请使用新密码登录。", "success")
        return redirect(url_for("login_page"))

    @app.post("/reset-password/resend")
    def reset_code_resend() -> object:
        """Sends another password reset code."""

        email: str = str(session.get("reset_email", "")).strip()
        if not email:
            return redirect(url_for("forgot_password_page"))
        try:
            get_services().auth.resend_code(email, VerificationPurpose.PASSWORD_RESET)
        except DomainError as error:
            flash(str(error), "error")
        else:
            flash("新的验证码已发送。", "success")
        return redirect(url_for("reset_password_page"))

    @app.get("/account/password")
    def change_password_page() -> object:
        """Shows the signed-in password change form."""

        if session_member_id() is None:
            return redirect(url_for("login_page"))
        return render_template(
            "account_action.html",
            mode="change_password",
            email="",
            error="",
            form_action=url_for("change_password_form"),
            resend_action="",
        )

    @app.post("/account/password")
    def change_password_form() -> object:
        """Changes the signed-in member's password."""

        member_id: str | None = session_member_id()
        if member_id is None:
            return redirect(url_for("login_page"))
        new_password: str = request.form.get("new_password", "")
        confirm_password: str = request.form.get("confirm_password", "")
        error: str = ""
        # Check confirmation before verifying the current password.
        if new_password != confirm_password:
            error = "两次输入的密码不一致。"
        else:
            try:
                get_services().auth.change_password(
                    member_id,
                    request.form.get("current_password", ""),
                    new_password,
                )
            except DomainError as domain_error:
                error = str(domain_error)
        if error:
            return (
                render_template(
                    "account_action.html",
                    mode="change_password",
                    email="",
                    error=error,
                    form_action=url_for("change_password_form"),
                    resend_action="",
                ),
                400,
            )
        flash("密码已修改。", "success")
        return redirect(url_for("index"))

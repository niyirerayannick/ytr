# YTR Accounts and Phase B

## Overview

YTR keeps Django's built-in `User` model and extends the existing one-to-one `Profile` model.

This Phase B release adds:

- profile name, phone, and language preferences
- privacy consent tracking and policy version
- email verification before activation
- password reset support using Django's built-in token flow
- an upgraded member dashboard titled My YTR

## Profile fields

The profile model now includes:

- `full_name`
- `phone_number`
- `preferred_language` (`en` or `rw`)
- `privacy_accepted_at`
- `privacy_policy_version`

These fields are nullable/blank compatible for legacy users and are progressively populated during registration.

## Registration flow

The public signup form collects:

- username
- full name
- email
- optional phone
- language
- password
- privacy consent

The account is created as inactive until the email verification step succeeds.

## Verification and login

After signup, the app sends a verification email with a signed token. The user clicks a link under `/accounts/verify-email/.../` and the account is activated.

This keeps the project aligned with the moderated member flow while still delivering a daily-discipleship UX without a custom user model.

## Password reset

Django's built-in password reset routes are enabled under the accounts app, so users can request a reset link from the login screen.

## My YTR dashboard

The member dashboard now presents:

- greeting using the profile's display name
- today’s devotion or a guided empty state
- next gathering
- resource discovery cards for Read / Listen / Watch
- saved resources and RSVP summary
- testimony and prayer request entry points

## Portal roles and profile settings

The project retains one Django `User` model and the existing `Profile` relation. The additive `accounts.0004_portal_role_groups` migration creates these Django Groups and maps existing profile roles without changing user records:

- `User` — My Spiritual Journey
- `Author` and `Editor` — YTR Studio
- `Administrator` and `Super Administrator` — YTR Management

All existing accounts receive the `User` group. Existing author/admin profiles also receive their corresponding group; existing superusers receive both administrator groups. New email and Google registrations receive only the ordinary `User` group. Group membership controls portal access; the administrator groups do not set `is_staff` or `is_superuser`. Django Admin remains restricted by Django's native staff/superuser checks.

The portal switcher only shows portals granted to the signed-in account. YTR Studio continues to use the existing author routes and ownership filters; Editor membership does not expose administration or editorial-review actions. The account profile form changes only the signed-in user's name, phone number, and language preference. Email and role/group membership are not editable there.

Deployments must run `python manage.py migrate` to create the Groups and assign existing accounts. Role-group assignments can be managed by authorized staff through Django Admin's user/group interfaces. Keep the existing `KINYARWANDA_ENABLED=False` setting unchanged; new portal and profile interface strings use Django translation markers.

## Security notes

- the registration form contains a honeypot field to reject bot submissions
- only safe same-host redirect targets are used for member actions
- authenticated member routes remain restricted to the correct role
- sign-in and registration requests are throttled by client IP; production should also use a shared cache and reverse-proxy limits as described in `docs/security.md`

## Google authentication

Google sign-in is optional. Set both values in the deployment environment or secret manager:

```text
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
```

The Google button is shown disabled with a setup notice until both values are present; email/password sign-in and registration continue to work. Credentials are only read by Django and are never rendered into page source. The provider requests only `openid`, `email`, and `profile`, uses PKCE, and validates OAuth state through django-allauth.

Create a Google OAuth client with application type **Web application**. Add these authorized origins and redirect URIs to the client:

| Environment | Authorized JavaScript origin | Authorized redirect URI |
| --- | --- | --- |
| Local development | `http://localhost:8000` | `http://localhost:8000/accounts/google/login/callback/` |
| Local development | `http://127.0.0.1:8000` | `http://127.0.0.1:8000/accounts/google/login/callback/` |
| Production | `https://chayilfnd.cloud` | `https://chayilfnd.cloud/accounts/google/login/callback/` |

Use the same hostname consistently between the browser, `ALLOWED_HOSTS`, and the callback URI. The production callback must use HTTPS. No Google API scopes beyond the identity scopes above are requested.

New Google registrations require a verified Google email and explicit completion of the signup form. They receive the existing ordinary member profile; Google sign-in never grants staff or administrator privileges. A matching local email is not linked automatically. To link it, the user must sign in to the existing account and complete the connection flow for that same verified email. Account connections are available at `/accounts/3rdparty/`.

## Deployment and configuration

The project uses Django's built-in user model; no custom user-model schema migration is required. Deployments must run `python manage.py migrate` to apply the additive `accounts.0004_portal_role_groups` membership migration and any pending Sites/allauth migrations. The production container already runs migrations at startup; review the migration plan and take the normal database backup before deployment.

Set `PRIVACY_POLICY_URL` and `TERMS_OF_USE_URL` to approved policy documents. The authentication pages intentionally omit each link when its URL is unset. The public homepage is not treated as a policy document, so the current production root URL should not be configured as the Privacy Policy until it points to the approved text.

The authentication pages use a scoped Django locale middleware and provide English/Kinyarwanda strings from `locale/rw/LC_MESSAGES/django.po`. Compile catalogs with `python manage.py compilemessages` in environments where gettext is available before packaging translations. Other public pages remain on the configured default language, and the existing `KINYARWANDA_ENABLED` setting is unchanged.

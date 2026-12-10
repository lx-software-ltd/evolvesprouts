# Plan: Shared access scopes

**Status**: Draft. Not ready to implement. Phase 4 is blocked on the open question below.
**Zone**: red. Enforcement touches database migrations, authorizers, and CDK. A human pairs on that work after this plan is accepted.

## Goal

Operators will manage one list of groups and one list of scopes. Staff users and API keys share that grid. They do not share doors.

A person calls `/v1/admin` and `/v1/user`. An API key calls `/v1/partner`. A scope granted to a group is checked only on the door that caller already uses. A key with WhatsApp view keeps the redacted partner payload. A person with the same scope uses the staff inbox. Neither credential can present itself to the other door.

## What this revision changes

The previous draft let either credential call either route family, treated Admin as a column an operator could clear, and moved every existing admin key onto that column. Those three choices are withdrawn.

- Keys stay on `/v1/partner`. People stay on `/v1/admin` and `/v1/user`.
- Admin holds every scope in code. The Admin column is shown ticked and is not editable.
- Access, the ability to change groups and edit the grid, belongs to Admin only and is not a checkbox.
- `billing_enabled` stays on `api_keys` until the open question is decided. The first migrations do not drop it.
- The Cognito `user` group is not created yet. The authorizer allow-list stays `admin`, `manager`, and `instructor`.

## Words

| Word | Meaning |
| --- | --- |
| Group | The role on a person or an API key. The grid columns are Admin, Manager, Instructor, and User. A fifth column is possible only under the open question. |
| Scope | One capability. The grid rows use screen names. The word is not used for the value stored on a key. |
| Door | The route family a credential may call. Staff door: `/v1/admin` and `/v1/user`. Token door: `/v1/partner`. |
| API key | An `esk_` token. Conversation sometimes calls these partner keys. |
| Organisation partner key | `organizations.partner_key`, a public slug. This plan leaves it alone. |

The database column `api_keys.scope` keeps its name for one release and stores the group. The admin JSON field for that value is `group`. For one release the response also returns `scope` as a copy of `group`, so existing clients that read `admin` or `user` keep working. OpenAPI marks `scope` on the key as the deprecated copy and uses `group` as the field to write. Capability rows in the Permissions API are `scopes`, and they are not the key field.

## Groups and hierarchy

Admin, Manager, Instructor, and User are the columns. Each person and each key has one effective group.

Admin is not stored as ticks. Code defines Admin as every scope in the catalogue. The save API rejects a body that tries to clear or withhold a scope on Admin.

Editable columns are Manager, Instructor, and User. The hierarchy is:

- Manager includes every scope Instructor has.
- Manager includes every scope User has.
- Instructor and User are not ordered against each other.

Checkbox behaviour:

- Ticking a scope for User or Instructor ticks it for Manager. Admin already has it.
- Clearing a scope on Manager clears it on Instructor and User.
- Ticking Edit ticks View for that scope, then the rules above run.
- Access cannot be ticked for Manager, Instructor, or User. It is not a row.

An admin cannot clear their own access by editing the grid, because Admin is the full set. They also cannot change their own group. Clearing Manager narrows Instructor and User and leaves the signed-in admin in place. That replaces the earlier rule that clearing Admin cascades downward. That rule was unreachable: only an Admin can save, and an Admin could not clear their own group.

## Several Cognito groups

Cognito does not enforce one group. `cognito:groups` is a list. The admin screen writes one staff group, and the Cognito console can attach more than one. This repo's pre-signup and post-authentication triggers do not add a Google group. The token can still carry names this app does not treat as roles.

The effective group is the highest known name present:

1. Admin
2. Manager
3. Instructor
4. User

Unknown names are ignored. They grant nothing. Zero known names grants nothing: the staff authorizer already denies a token with none of `admin`, `manager`, and `instructor`, and this plan does not add `user` to that allow-list. A person whose only names are unknown never reaches a handler.

A key stores one group. The check constraint allows only the known names. A missing or unknown key group denies the token door.

## Doors

Each API Gateway method has one authorizer. The token authorizer runs in the VPC, without NAT, and reads the key from RDS Proxy. The Cognito authorizer runs outside the VPC so it can fetch JWKS. This plan does not merge those authorizers, does not move either one, and does not add a second identity source to a method.

Consequences that stay true because the doors stay split:

- Staff WhatsApp returns `wa_id`. Staff Meta returns `platform_user_id` and `page_id`. Partner WhatsApp and partner Meta omit them. A User key cannot call the staff inbox.
- Partner billing requires `Idempotency-Key`. Staff billing does not. CSV export, payment delete, and the bill-to lookup stay on the staff door. An API key cannot reach them.
- Key-use mail reports paths under `/v1/partner` only. Keys never call staff routes, so those calls do not need a new report.
- `partner_billing_idempotency.api_key_id` is `NOT NULL`. Cognito users do not call partner billing, so they do not need a row there.

A scope row names the doors it applies to. On the token door the handler uses the partner payload and the partner safeguards. On the staff door the handler uses the staff payload.

## Scopes

"View" is read. "Edit" is view plus create, update, delete, and the other actions named in the row. "Yes" is a single capability. Admin is fixed and holds every row, so the Admin column is omitted here. Blank means the editable group does not have the scope.

The seed matches today's staff app and today's read-only key. It does not give a key new money access. Token-door money stays behind `billing_enabled` until the open question is decided, even where the staff columns show Edit.

| Scope | Door | What it covers | Manager | Instructor | User |
| --- | --- | --- | --- | --- | --- |
| Console | Staff | Open the staff app. Each screen still checks its own scope. | Yes | Yes | |
| Audit log | Staff | Read audit history. | View | View | |
| Files | Staff | `/v1/admin/assets` for a non-guide asset, and granted files on `/v1/user/assets`. | Edit | Edit | |
| All files | Staff | Skip the grant check on `/v1/user/assets` only. | Yes | | |
| Guides | Both | Guide assets. Token door: `/v1/partner/guides`. Staff door: an asset whose type is guide. | Edit | Edit | View |
| Contacts | Both | Contact records, search, merge, and the contact map. | Edit | Edit | View |
| Notes | Both | Notes on a contact. | Edit | Edit | View |
| Families | Both | Families and members. | Edit | Edit | View |
| Organisations | Both | Organisations that are not the Vendors or Partners screens. | Edit | Edit | View |
| Mailchimp | Staff | Sync status, orphans, and starting a sync. | Edit | Edit | |
| Vendors | Both | Organisations with the vendor relationship. Finance → Vendors on the staff door. User has view because a read-only key can already read those rows. | Edit | Edit | View |
| Partners | Both | Organisations with the partner relationship. Services → Partners on the staff door. The name is that screen. User has view for the same reason as Vendors. | Edit | Edit | View |
| Venues | Both | Locations and geocoding. Location delete stays on the staff door. | Edit | Edit | View |
| Areas | Both | Geographic areas. Token door is view only. | Edit | Edit | View |
| WhatsApp | Both | Conversations and messages. Token payloads omit phone numbers and `wa_id`. | View | View | View |
| WhatsApp import | Staff | Import a WhatsApp chat export. | Yes | Yes | |
| Messenger | Both | Messenger conversations and messages. Token payloads omit page-scoped ids. | View | View | View |
| Instagram | Both | Instagram conversations and messages. Token payloads omit page-scoped ids. | View | View | View |
| Inbox import | Staff | Backfill Messenger and Instagram threads. | Yes | Yes | |
| Service catalogue | Both | Services and cover images. Cover upload stays on the staff door. | Edit | Edit | View |
| Instances | Both | Scheduled instances. | Edit | Edit | View |
| Enrollments | Staff | Who is enrolled on an instance. | Edit | Edit | |
| Discount codes | Staff | Discount codes and their usage. | Edit | Edit | |
| Certificates | Staff | Completion certificates, including preview, PDF, and void. | Edit | Edit | |
| Calendar | Staff | Manual blocks. | Edit | Edit | |
| Leads | Staff | Pipeline, lead notes, merge, and AI suggestions. | Edit | Edit | |
| Daily plan | Staff | The daily plan, questions, instructions, and completions. The dashboard reads this. | Edit | Edit | |
| Sales analytics | Staff | Lead analytics. | View | View | |
| Sales settings | Staff | Lead settings. | Edit | Edit | |
| Client invoices | Both | Draft, issue, void, email, and PDF. Token door keeps `Idempotency-Key`, bill-to email rules, and no preview upload. Staff door also has CSV export. | Edit | Edit | |
| Payments | Both | Record, update, confirm, and refund. Payment delete stays on the staff door. | Edit | Edit | |
| Allocations | Both | Allocate a succeeded payment. | Edit | Edit | |
| Expenses | Staff | Expenses, bulk import, mark paid, reparse, and amend. | Edit | Edit | |
| Tax | Staff | The tax-year report. | View | View | |
| Tags | Staff | The tag catalogue and tags on a contact. | Edit | Edit | |
| Forms | Staff | Form answers, export, and clear. | Edit | Edit | |
| Polls | Staff | Poll answers, export, and clear. | Edit | Edit | |

There is no QR codes scope. That screen builds links in the browser and has no backend route. Anyone who can open the app with Console can open it.

There is no separate Dashboard scope. Each card uses the scope of the function it shows.

Files and All files match the code, not the earlier description. `GET /v1/admin/assets` lists every asset for any staff caller, including an instructor. The granted-only rule is `GET /v1/user/assets`, and that route serves any signed-in pool user. Instructors keep Files edit, so the Assets screen stays. They do not get All files, so `/v1/user/assets` still hides ungranted files. This plan does not start filtering `/v1/admin/assets` by grant.

## Routes that share a handler

The scope is not always the path prefix. The registry carries a discriminator. An unmapped route or an unmapped discriminator returns 403.

| Call | Scope |
| --- | --- |
| `/v1/admin/assets` and `/v1/partner/guides` when the asset type is guide | Guides |
| `/v1/admin/assets` for any other asset | Files |
| `/v1/user/assets` | Files, and All files skips the grant check |
| `/v1/admin/organizations` and `/v1/partner/organizations` when `relationship_type` is `vendor` | Vendors |
| Same routes when `relationship_type` is `partner` | Partners |
| Same routes otherwise | Organisations |
| `/v1/partner/meta/conversations` | Messenger or Instagram, chosen from the channel. A list returns only channels the caller can view. |
| `/v1/admin/billing/export` | Client invoices view. Staff door only. |
| `DELETE` of a payment on the staff door | Payments edit. This route is not on the token door. |
| `/v1/admin/billing/dashboard/resolve-bill-to-primary-contacts` | Client invoices edit |
| `/v1/admin/billing/enrollments/recent-for-invoicing` and the partner equivalent | Client invoices edit. The partner call also requires the token money gate. |

## Routes with no row of their own

These stay in the registry. Default deny covers anything left out.

| Route | Rule |
| --- | --- |
| `/v1/admin/users` | Access. Listing pool users is the same gate as changing them. |
| `/v1/admin/cognito-users` and `/v1/admin/api-keys` | Access for list, create, update, and revoke. |
| `/v1/admin/instructors` | Instances view. The instance editor needs this list. |
| `/v1/admin/families/picker` | Allowed when the caller has Families view, Enrollments edit, or Client invoices edit. |
| `/v1/admin/organizations/picker` | Allowed when the caller has Organisations view, Vendors view, Partners view, Enrollments edit, or Client invoices edit. |
| `/v1/admin/contacts/search` | Allowed when the caller has Contacts view, Enrollments edit, or Client invoices edit. |

A screen that needs a picker is usable when the parent scope is held. The picker route uses the same dependency, so the client does not need a second scope the operator cannot see.

## Access and escalation

Access is code, not a cell. The only group that has it is Admin. The save API rejects a grid that grants it to anyone else. A Manager cannot promote a user to Admin, create an Admin key, or edit the grid.

Listing users and listing keys require Access. Manager, Instructor, and User do not see those lists. Reading the Permissions grid requires Console. Saving it requires Access.

The signed-in admin cannot change their own group, disable themselves, or delete themselves. A key cannot change its own group. That last rule applies when a staff caller is acting on a key, and it also applies if a future caller is the key itself. This plan does not give keys a way to call the staff user and key routes.

## When a change is visible

The token authorizer result is cached for 300 seconds. CDK sets `resultsCacheTtl` to 300 seconds, and `backend/infrastructure/test/api-stack.test.ts` locks that value. The cached context includes the group stored at authorization time. Handlers that enforce a key's group re-read `api_keys` on the request, so a group change is visible to a request that still passes the authorizer. Revocation is still bounded by that 300 second cache: a cached Allow does not reach the handler.

The user pool sets no access-token or ID-token validity. Cognito's default is one hour. The staff authorizer cache is five minutes. After a person's group changes, the old token keeps the old groups until it expires, which can be up to one hour. This plan does not change token lifetimes.

## Audit

Changing a person's group updates Cognito, which does not write `audit_log`. The handler also writes an application audit row in the same request: actor subject, target subject, previous group, and new group. The row stores subjects and group names. It does not store the email address or a token.

Changing a key's group updates `api_keys` and is already covered by the table audit trigger. The trigger payload redacts `key_hash`. The application row for a person's group change is included in the redaction test.

## Permissions screen

Audit gains a Permissions tab beside Logs, API keys, and Users.

Rows are the scopes above, in that order. Columns are Admin, Manager, Instructor, and User. Admin is disabled and fully ticked. Manager, Instructor, and User are editable under the hierarchy rules. The scope name and its one-line description stay visible, including which groups include it.

A caller needs Console to open the tab. User has no Console in the seed, so a person in User does not open the app and does not see the tab. Saving requires Access.

`GET /v1/admin/me/scopes` returns the signed-in person's effective scopes. `apps/admin_web/src/lib/auth.ts` keeps using Cognito groups for the front door (`hasStaffAdminAccess`). Screens use `me/scopes` to hide actions the caller cannot perform. A staff route still enforces the scope when the screen does not.

## Assigning a group

The Users screen offers Admin, Manager, and Instructor until a person needs the User group. Creating the Cognito `user` group, and adding it to the authorizer allow-list, waits for that need. Keys can already be stored as `user` without a pool group.

The API key screen labels the field Group. Create chooses the group. An existing key can move between the groups that do not change its money access. Name, secret, and expiry stay fixed. Revoke stays as it is.

Phase 3 does not move an admin key onto Manager or Instructor, and does not clear `billing_enabled`. Those moves are phase 4.

## Enforcement

`access_groups`, `access_scopes`, and `access_group_scopes` store the editable columns. Admin is applied in code on read, not by trusting stored ticks for that column.

A route registry lists every staff route, user-asset route, and partner route. Each entry has a scope, or a dependency rule from the tables above, and a discriminator when several scopes share a path. The handler denies when the caller's effective group lacks that scope. A route missing from the registry returns 403.

Partner handlers keep `require_api_token`, the GET-only behaviour for a User group, idempotency on billing writes, and the redacted inbox serializers. The scope check is added beside those checks. It does not replace them.

Staff handlers keep `require_admin_identity`. The scope check runs after that. The Cognito allow-list is unchanged, so a token with no staff group still fails before the handler.

New modules hold the registry, the scope check, and the Permissions handlers. `backend/src/app/api/admin.py` is 500 lines and `admin_cognito_users.py` is 475. Those files stay at or under the limit. `admin.py` remains dispatch. If registering a route would pass 500 lines, the registrations move out in that same change. Group-change audit and the self-group rule live in the new module that performs the Cognito update.

## Phases

Each phase is separately acceptable. Later phases do not start inside an earlier phase's pull request.

1. **Catalogue, no behaviour change.** Tables, seed, route registry, and tests that the registry covers every route. Read-only Permissions tab. `me/scopes` derived from the current staff group and the current key rules. `billing_enabled` still gates partner billing.
2. **Enforce the seed.** Handlers consult the registry and re-read the key row. Default deny is on. A before-and-after matrix shows staff access and partner access unchanged, including instructor Assets listing, granted-only `/v1/user/assets`, partner inbox redaction, and partner billing still requiring `billing_enabled`.
3. **Edit the grid and assign groups.** Hierarchy, Access fixed to Admin, self-group rules, audit rows for person group changes, and per-screen gating from `me/scopes`. Key money behaviour is unchanged.
4. **Key money migration.** Blocked on the open question. This is the only phase that may change what an existing admin key can do.

## What stays true through phase 3

- A person and a key each have one effective group.
- User's scopes are a subset of Manager's. Instructor's scopes are a subset of Manager's. Admin holds every scope.
- Access is Admin only.
- The signed-in admin cannot change their own group, disable themselves, or delete themselves.
- A User key stays read-only on the token door.
- An admin key does not gain billing, expenses, the audit log, or Access.
- Invoice lifecycle stays draft, issued, or void. Paid stays a derived settlement.
- Guide publish still checks the stored object before a guide becomes public.
- WhatsApp partner payloads omit phone numbers. Meta partner payloads omit page-scoped ids.
- Audit `user_id` for a key remains `api-key:<id>`.
- Plaintext tokens are shown once and are not logged.
- Production attestation stays fail-closed.

## Non-goals

- Letting a key call `/v1/admin` or `/v1/user`, or letting a person call `/v1/partner`.
- A combined authorizer, a NAT path for the Cognito authorizer, or moving the token authorizer out of the VPC.
- Creating, renaming, or deleting groups from the screen.
- Changing token lifetimes.
- Changing invoice, payment, PDF, or receipt behaviour.
- Changing `organizations.partner_key`.
- Dropping `api_keys.scope` or `billing_enabled` in phases 1 to 3.
- Filtering the staff Assets list by grant.

## Files

Phases 1 to 3 will touch these areas. This pull request only updates the plan.

- A migration under `backend/db/alembic/versions/` for the three access tables and the seed. It does not drop `billing_enabled`.
- `backend/db/seed/seed_data.sql` assessed against the new tables. Scope rows live in the migration. No personal data.
- New model, repository, registry, and handler modules under `backend/src/app/`.
- `docs/api/admin.yaml` for the Permissions routes, `group` on keys, and `GET /v1/admin/me/scopes`.
- `apps/admin_web` for the tab, `me/scopes`, and the Group field.
- `docs/architecture/security.md`, `database-schema.md`, and `decisions.md` when enforcement changes behaviour. Phase 1 records the catalogue without claiming the billing grant has moved.

`customer_billing.py` and the invoice PDF service stay unchanged.

## Done when

Phase 2 is done when a test proves every route in `docs/api/admin.yaml`, `docs/api/partner.yaml`, and `/v1/user/assets` is in the registry, and a second test records the before-and-after matrix for a Manager, an Instructor, an Admin person, an admin key with `billing_enabled` false, an admin key with `billing_enabled` true, and a user key.

Also required for the phase that introduces them:

- `pytest tests/test_alembic_revision_contract.py`
- `npm run test:infra` in `backend/infrastructure`
- A redaction test for the person group-change audit row and for `key_hash` on key audit payloads
- `pre-commit run ruff`, `ruff-format`, `check-file-length`, and `check-pii` on the touched Python files
- `node scripts/check-cdk-admin-api-routes.mjs`
- OpenAPI lint for the changed specs
- Admin web `npm run generate:admin-api-types`, `npm run check:admin-api-types`, and vitest for the Permissions tab
- A browser pass of the tab: Admin is disabled and full; ticking User ticks Manager; clearing Manager clears User and Instructor; the signed-in admin cannot change their own group

## Rollback

Phases 1 to 3 add tables and do not drop `billing_enabled`. The column stays populated. Rollback drops `access_group_scopes`, `access_scopes`, and `access_groups`, and the handlers go back to today's group and `billing_enabled` checks. Key values are still `admin` or `user`. No backup restore is required.

Phase 4, if it runs, still does not drop `billing_enabled`. Handlers stop reading it only while that phase is in place. Rollback of phase 4 points the handlers at the column again. Keys are not left without a stored money flag.

This plan does not move existing keys to Manager or Instructor. There is no reverse mapping for that move because the move is not in the plan.

## Open questions

One question blocks phase 4. Phases 1 to 3 do not depend on it.

Existing admin keys are `scope=admin` plus a separate `billing_enabled` flag. No group in the grid is "record edit, no money": Manager and Instructor include client invoices because those people use Finance today, and Admin holds every scope. Putting those keys in Admin would give them partner billing they never opted into, which reverses the grant recorded in `docs/plans/partner-billing-api.md` and `docs/architecture/decisions.md`.

Choose one:

1. **Accept the widening.** An admin key gains partner billing. `billing_enabled` stops being read. Expenses, the audit log, and Access stay unreachable because keys stay on the token door.
2. **Add an Integration group.** Recommended. Keys with `billing_enabled` false move to Integration. That column has the token-door record edits a current admin key has, and it has no money scopes. It sits under Manager, so it cannot outrank Manager. People are not seeded into it. Keys with `billing_enabled` true stay on Admin and gain partner billing, which they already have. Access stays Admin-only in code, so Integration cannot be given Access.
3. **Re-issue keys.** Existing keys keep `scope` and `billing_enabled` until an operator revokes them and creates a new key. New keys use the grid. Old keys never change permission in a migration.

Until one of these is chosen, phase 4 does not start, and partner billing keeps requiring `billing_enabled`.

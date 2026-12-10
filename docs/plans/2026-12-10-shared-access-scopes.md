# Plan: Shared access scopes

**Status**: Draft. Implementation has not started.
**Zone**: red. The work touches database migrations, the Cognito and API-token authorizers, and CDK route registration. A human pairs on the implementation after this plan is accepted.

## Goal

Operators will manage one list of groups and one list of scopes for both staff users and API keys. A group is a bundle of scopes. A user and a key assigned to the same group receive the same scopes.

Audit will gain a Permissions tab: scopes in rows, groups in columns, and a checkbox for each scope in each group. Users and API keys will each belong to one group. An admin will be able to change another user or key's group, and will not be able to change their own.

## Summary

Staff sign-in today uses three Cognito groups: Admin, Manager, and Instructor. API keys store a separate field called `scope` with two values, `admin` and `user`, plus a per-key `billing_enabled` flag. Those are the same idea as a group, under a different name, and the two lists do not match.

This plan replaces both with:

- **Groups:** Admin, Manager, Instructor, User.
- **Scopes:** one capability each, named for the screen or action, with no Admin or Partner prefix.
- **One grid** that applies to a person and to a key in that group.

The User group is a subset of Manager. Instructor is a subset of Manager. Manager is a subset of Admin. A lower group cannot hold a scope the group above it lacks.

## Words

| Word | Meaning |
| --- | --- |
| Group | The role stored on a user or an API key. The four groups are Admin, Manager, Instructor, and User. |
| Scope | One capability inside a group. The Permissions grid is one row per scope. |
| API key | An `esk_` token that calls the token routes. In conversation these are sometimes called partner keys. |
| Organisation partner key | The public slug on an organisation (`organizations.partner_key`). It is not a credential and this plan leaves it alone. |

The database column on `api_keys` stays named `scope` so existing rows and the token authorizer keep working. It stores the group name. The screen calls the field Group. Allowed values become `admin`, `manager`, `instructor`, and `user`.

## Groups

Each user has one Cognito group. Each API key has one group. The Permissions columns are these four groups, in this order: Admin, Manager, Instructor, User.

The Cognito user pool gains a `user` group so a person can be assigned to it. People already in Admin, Manager, or Instructor stay there. Keys with `admin` move to Admin. Keys with `user` move to User.

This plan does not add a way to create or delete groups.

## Hierarchy

The grid obeys this inclusion, and the save API rejects a grid that breaks it:

- Admin includes every scope Manager has.
- Manager includes every scope Instructor has.
- Manager includes every scope User has.

Instructor and User are not ordered against each other. Instructor can open the app. User, in the seed below, cannot. User can read records that an instructor can also read, because Manager holds both sets.

The checkboxes maintain the hierarchy as they are clicked:

- Ticking a scope for User or Instructor ticks it for Manager and Admin.
- Ticking a scope for Manager ticks it for Admin.
- Clearing a scope on Admin clears it on Manager, Instructor, and User.
- Clearing a scope on Manager clears it on Instructor and User.
- Ticking Edit ticks View for that scope, then the rules above run.

An admin cannot clear scopes on the group they currently belong to. Console and Access stay ticked on Admin. Those two locks keep the signed-in admin from removing their own way back to this screen.

## Scopes

Names follow the admin screens. "View" is read. "Edit" is view plus create, update, delete, and the other actions named in the row. A single "Yes" is a capability that has no separate edit step.

The seed below is the starting grid. It keeps today's staff app usable, it keeps a User key read-only, and it satisfies the hierarchy. Blank means the group does not have that scope.

| Scope | What it covers | Admin | Manager | Instructor | User |
| --- | --- | --- | --- | --- | --- |
| Console | Open the staff app. Each screen still checks its own scope. | Yes | Yes | Yes | |
| Access | Change groups, edit this grid, and create, update, or revoke users and API keys. | Yes | | | |
| Audit log | Read the audit history. | View | View | View | |
| Files | Files shared with the caller. | Edit | Edit | Edit | |
| All files | Every file, including files with no personal grant. | Yes | Yes | | |
| Guides | Website guides: list, add, upload, publish, and delete a guide this caller created. | Edit | Edit | Edit | View |
| Contacts | Contact records, search, merge, and the contact map. | Edit | Edit | Edit | View |
| Notes | Notes on a contact. | Edit | Edit | Edit | View |
| Families | Families and their members. | Edit | Edit | Edit | View |
| Organisations | Organisations and their members, apart from the Vendors and Partners screens. | Edit | Edit | Edit | View |
| Mailchimp | Sync status, orphans, and starting a sync. | Edit | Edit | Edit | |
| Vendors | Finance → Vendors. These are organisations with the vendor relationship. | Edit | Edit | Edit | |
| Partners | Services → Partners. These are organisations with the partner relationship. The name is that screen, not the API key. | Edit | Edit | Edit | |
| Venues | Locations and geocoding. | Edit | Edit | Edit | View |
| Areas | Geographic areas. | Edit | Edit | Edit | View |
| WhatsApp | WhatsApp conversations and messages. Phone numbers stay hidden. | View | View | View | View |
| WhatsApp import | Import a WhatsApp chat export. | Yes | Yes | Yes | |
| Messenger | Messenger conversations and messages. | View | View | View | View |
| Instagram | Instagram conversations and messages. | View | View | View | View |
| Inbox import | Backfill Messenger and Instagram threads. | Yes | Yes | Yes | |
| Service catalogue | Services and cover images. | Edit | Edit | Edit | View |
| Instances | Scheduled instances of a service. | Edit | Edit | Edit | View |
| Enrollments | Who is enrolled on an instance. | Edit | Edit | Edit | |
| Discount codes | Discount codes and their usage. | Edit | Edit | Edit | |
| Certificates | Completion certificates, including preview, PDF, and void. | Edit | Edit | Edit | |
| Calendar | Manual blocks on the calendar. | Edit | Edit | Edit | |
| Leads | The sales pipeline, lead notes, merge, and AI suggestions. | Edit | Edit | Edit | |
| Daily plan | The daily plan, its questions, instructions, and completions. The dashboard reads this. | Edit | Edit | Edit | |
| Sales analytics | Lead analytics. | View | View | View | |
| Sales settings | Lead settings. | Edit | Edit | Edit | |
| Client invoices | Draft, issue, void, email, and download the PDF. | Edit | Edit | Edit | |
| Payments | Record, update, confirm, and refund payments. | Edit | Edit | Edit | |
| Allocations | Allocate a succeeded payment to an invoice. | Edit | Edit | Edit | |
| Expenses | Expenses, bulk import, mark paid, reparse, and amend. | Edit | Edit | Edit | |
| Tax | The tax-year report. | View | View | View | |
| Tags | The tag catalogue and tags on a contact. | Edit | Edit | Edit | |
| Forms | Form answers, export, and clear. | Edit | Edit | Edit | |
| Polls | Poll answers, export, and clear. | Edit | Edit | Edit | |
| QR codes | The website QR code screen. | View | View | View | |

User holds only View, and only on the records a read-only key can already read. Manager holds every one of those, plus edit, plus the staff screens. Instructor matches Manager except All files, which matches today's asset rule: an instructor sees files granted to them, and an admin or manager sees every file. Admin matches Manager plus Access.

There is no separate Dashboard scope. The dashboard shows the daily plan and other cards, and each card uses the scope of that function.

Vendor and partner organisation rows stay organisation rows. The Vendors and Partners scopes gate those two screens and writes that set the matching relationship. Other organisation screens use Organisations.

## Permissions screen

Audit gains a fourth tab, Permissions, beside Logs, API keys, and Users.

The table lists every scope above, grouped in that same order. The first column is the scope name and the one-line description, including which groups currently include it. The other columns are Admin, Manager, Instructor, and User.

Where a scope has view and edit, the cell has two checkboxes, View and Edit. Where the table shows a single Yes, the cell has one checkbox. The hierarchy rules run on every click. Save sends the whole grid. Only a caller in Admin, with the Access scope, can save. Manager, Instructor, and User can open the tab and read it.

A saved change is written to the audit log. The actor is the Cognito subject, or `api-key:<id>` when the caller is a key.

## Assigning a group

Audit → Users already has a Group field. Its choices become Admin, Manager, Instructor, and User.

Audit → API keys gains the same field. Create chooses the group. An existing key can be moved to another group. The name, secret, and expiry stay fixed after create. Revoke stays as it is.

Rules for a change:

- The caller has the Access scope.
- The caller cannot change their own user's group. Today the API blocks clearing your own group and still allows a switch from Admin to Manager. After this, the signed-in admin's group stays unchanged.
- The caller cannot change the group of the API key presented on the request.
- The caller cannot disable or delete their own user. That rule already exists.

A person's new group takes effect when their token refreshes, because the group is a claim in the Cognito token. A key's new group is read from the database on the next request. A revoked key can still pass the authorizer cache for up to five minutes, which is the current cache.

## How a saved checkbox is enforced

The grid is stored in Postgres and is the source of the decision.

- `access_groups` holds the four groups. The staff rows use the Cognito group names.
- `access_scopes` holds the rows above.
- `access_group_scopes` holds the ticked cells.
- The migration seeds the table in this document.

A route declares the scope it requires. The handler loads the caller's group and allows the call when that group includes the scope. View routes require the view scope. Edit routes require the edit scope. Token routes and staff routes use the same table.

Both credentials can reach a route whose scope their group includes:

- A Cognito user calling a staff route is allowed when their group includes that scope.
- An API key calling a token route is allowed when its group includes that scope.
- An API key calling a staff route is allowed on the same condition. This is how an Admin key changes another user or key's group.
- A Cognito user calling a token route is allowed on the same condition.

The Cognito authorizer will admit all four groups. Console is what opens the app: a person whose group lacks Console receives the existing access-denied state. The API-token authorizer keeps checking that the key is active and passes the group name through. It does not cache the grid. Handlers read the grid so a saved checkbox applies on the next request.

Public website routes, webhooks, and the browser-visible website key stay outside this grid.

## What changes for people and keys that already exist

- Manager and Instructor lose the ability to create users, create keys, and change groups. Access is on Admin only. Ticking Access for Manager would give it back, and the hierarchy would also tick it for Admin.
- A person moved to User can sign in and cannot open the app, until Console is ticked for User.
- An Admin key gains the staff capabilities of the Admin group, including client invoices, payments, allocations, expenses, and Access. The per-key `billing_enabled` flag is retired because billing is now scopes on the group. Keys that were created with billing left off gain those money scopes by being in Admin. That widening is a consequence of one shared Admin group: an Admin key can do what an Admin person can do.
- A User key keeps view access to the records in the User column and does not gain edit, money, or Access.
- Existing admin and manager people keep the staff screens they use today, including Finance. Instructor people keep those screens and still do not see ungranted files.

## Non-goals

- Creating, renaming, or deleting groups.
- A scope finer than the rows in the table, such as a separate scope for voiding one invoice.
- Changing invoice, payment, PDF, or receipt behaviour. Money scopes are a check in front of the existing handlers.
- Changing `organizations.partner_key`.
- Renaming the `api_keys.scope` column.
- Editing the signed-in admin's own group, or the key the caller is using.

## Files

Implementation will touch these areas. This pull request adds only this plan.

- `backend/db/alembic/versions/` a new migration for the three access tables, the wider `api_keys.scope` check, and the seed.
- `backend/db/seed/seed_data.sql` assessed for the new tables. The seed rows for scopes live in the migration. No personal data.
- `backend/src/app/db/models/` and repositories for the access tables.
- `backend/src/app/api/` a route catalogue that maps each staff and token route to a scope, and the shared check.
- `backend/src/app/api/admin_cognito_users.py` and `admin_api_keys.py` for group assignment and the self rules.
- `backend/src/app/api/admin_api_keys.py` to stop accepting `billing_enabled` on create.
- `backend/lambda/authorizers/` so the Cognito authorizer admits the User group and the token authorizer passes the group.
- `backend/infrastructure/` for the Cognito group, the authorizer environment, and the Permissions routes.
- `docs/api/admin.yaml` and `docs/api/partner.yaml`.
- `apps/admin_web` Permissions tab, the shared Group field on users and keys, and generated API types.
- `docs/architecture/security.md`, `database-schema.md`, `lambdas.md`, and `decisions.md`.

`backend/src/app/services/customer_billing.py` and the invoice PDF service stay unchanged. The money check wraps the existing partner and admin billing handlers.

## Invariants this change preserves

- A user or key has one group.
- User's scopes are a subset of Manager's. Instructor's scopes are a subset of Manager's. Manager's scopes are a subset of Admin's.
- The signed-in admin cannot change their own group, disable themselves, or delete themselves.
- A key cannot change its own group.
- Console and Access remain on the Admin group.
- A User key remains read-only unless a checkbox in the User column says otherwise.
- Invoice lifecycle stays draft, issued, or void. Paid remains a derived settlement.
- Guide publish still checks the stored object before a guide becomes public.
- WhatsApp payloads still omit phone numbers. Messenger and Instagram payloads still omit page-scoped ids.
- Audit `user_id` for a key remains `api-key:<id>`.
- Plaintext API tokens are still shown once and are not logged.
- Production attestation stays fail-closed.

## Done when

The implementation is done when all of the following pass:

- `pytest` for the access-grid API, the hierarchy rules, the self-group rules, a User key blocked on an edit route, an Admin key allowed on a staff route it has a scope for, and an instructor still limited to granted files.
- `pre-commit run ruff --files`, `ruff-format`, `check-file-length`, and `check-pii` on the touched Python files.
- `node scripts/check-cdk-admin-api-routes.mjs`
- OpenAPI lint for `docs/api/admin.yaml` and `docs/api/partner.yaml`.
- Admin web `npm run generate:admin-api-types`, `npm run check:admin-api-types`, and vitest for the Permissions tab and the Group fields.
- A browser pass of Audit → Permissions: tick a scope for User and see Manager and Admin tick with it; clear it on Manager and see User and Instructor clear; confirm the signed-in admin cannot change their own group.

No seed change beyond the migration's scope rows. Say that in the implementation pull request.

## Rollback

Revert the route registration and the authorizer allow-list, then drop the migration: drop `access_group_scopes`, `access_scopes`, and `access_groups`, and restore the `api_keys.scope` check to `admin` and `user`. Keys moved to Manager or Instructor need a mapped value before that check returns. People placed only in the Cognito `user` group lose staff access when that group leaves the authorizer allow-list, which is the same outcome as Console being off.

Issued invoices and payments already written stay in the database. `billing_enabled` comes back with the reverted migration, and its previous values have to be restored from the backup taken before the migration runs.

## Open questions

None. The grid, the hierarchy, and the retirement of `billing_enabled` are the plan. Implementation waits for an explicit acceptance of this document.

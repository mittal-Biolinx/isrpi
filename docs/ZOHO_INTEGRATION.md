# Zoho CRM integration design (Biolinx layer only)

Status: **designed, not built.** Nothing is pushed to Zoho automatically, and ISRIP never sends emails or messages.

## Principles
- Only `bx_leads` rows a sales user has marked **qualified** can be pushed, one click per batch, by a person.
- Only fields from sources whose licence allows commercial use (`commercial_use_allowed = true`) are sent. ORCID- and Shodhganga-derived fields are excluded unless a licence is obtained.
- The national directory tables are never written by the CRM sync. Zoho IDs are stored only on `bx_leads.zoho_record_id`.
- Researchers who asked for removal (suppressed) are never pushed, and a later suppression triggers a "do not contact" flag update in Zoho.

## Mapping
| ISRIP (bx_lead / researcher) | Zoho module.field |
|---|---|
| institution | Accounts.Account_Name (upsert by name + city) |
| researcher full name | Leads.First_Name / Last_Name |
| designation, department | Leads.Designation, custom `Department` |
| official email (institutional domain only) | Leads.Email |
| product categories | custom multi-select `Biolinx_Categories` |
| relevance + evidence URLs | Leads.Description (with source links) |
| territory | Leads.Territory (via Zoho territory rules) |
| assigned_to | Leads.Owner |
| ISRIP lead id | custom `ISRIP_Lead_ID` (upsert key) |

## Flow
1. Sales user filters leads → marks qualified → clicks "Push to Zoho" (to be built).
2. Backend upserts Accounts then Leads through Zoho CRM REST API v8 (`/crm/v8/Leads/upsert`, duplicate check on `ISRIP_Lead_ID`), using OAuth (server-based client, refresh token stored as a secret).
3. Response IDs saved to `bx_leads.zoho_record_id`, status → `in_crm`, audit log entry written.
4. Nightly: pull Zoho lead status back into `bx_leads.follow_up_status` (read-only).

## Decisions needed before building
- Which Zoho data centre (India: zoho.in) and which org.
- Whether Leads or Contacts is the right target module for researchers already in Zoho.

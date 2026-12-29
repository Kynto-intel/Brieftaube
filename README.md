# Brieftaube for Hermes

**A [Hermes Agent](https://github.com/NousResearch/hermes-agent) plugin that answers customer mails for small shops:
it reads your mailbox, finds the Shopify order and prepares the reply. You click send.**

[![Hermes Agent plugin](https://img.shields.io/badge/Hermes_Agent-plugin-8b5cf6)](https://github.com/NousResearch/hermes-agent)
[![Hermes >= 1.1.0](https://img.shields.io/badge/Hermes-%E2%89%A5%201.1.0-blue)](plugin.yaml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

```bash
hermes plugins install Kynto-intel/Brieftaube --enable
```

Brieftaube reads your mailbox over IMAP, works out what a customer wants, looks up the matching Shopify order (read
only) and hands the agent a ready case. The agent only writes the reply text. Nothing is sent until you click
**Confirm & send** on the draft card in the chat.

*Brieftaube* is German for carrier pigeon.

Built with AI, and open about it: see [Built with AI](#built-with-ai).

![Mailbox with an open customer mail and photos](docs/screenshots/mailbox.png)

<details>
<summary>More screenshots</summary>

**Draft:** where the model cannot know something, it asks you instead of guessing.

![Draft with open points to settle](docs/screenshots/draft.png)

**Customers:** the orders and all mails in order.

![Customer file with order and history](docs/screenshots/customer.png)

**Topics:** your rules for each kind of mail.

![Rules for each topic](docs/screenshots/topics.png)

</details>

All names, addresses and orders in the screenshots are invented.

## What it does

- **Any IMAP mailbox.** Presets for IONOS, Gmail, GMX, WEB.DE, STRATO, iCloud and Yahoo, or your own server
  (SSL/TLS or STARTTLS). Sent replies are stored in your Sent folder and the original mail is flagged as answered.
- **Triage.** A rule-based classifier (German and English keywords, extendable) sorts mails into
  `order_status`, `payment`, `damaged_wrong`, `return_exchange`, `size_fit`, `cancel_change`, `product_question`, `other` and
  `not_customer` (newsletters and system mails, detected from mail headers).
- **Order lookup.** Order numbers such as `#1234` are taken from the mail. If one is found, the order is looked up
  by number only. If none is found, the sender's last orders are looked up by e-mail address only. An order whose
  e-mail does not match the sender is **withheld** from the agent, so a stranger cannot get order details by
  naming someone else's order number.
- **Ordered with another address?** Many people do. The reply then asks which address was used. Once the customer names
  it together with the order number, the order counts as theirs. You can also assign it yourself with a click on the draft.
- **Shop facts from your settings.** Payment methods (and methods you do *not* offer) come from your config, so
  the agent never guesses them.
- **Your rules.** General writing rules and rules per topic, edited in the app. The agent only gets the rules that fit
  the mail; "where is my order" is split by the state of the order (unpaid, not shipped, shipped, late).
- **The right name.** The greeting uses the name written in the mail, else the one of the order, and only then the
  sender's name. In a test mail the name of your own mail account is never used.
- **Every word in view.** Under "Topics" each topic shows its rule and all words it is recognised by, built-in ones too.
  Add your own, switch built-in ones off, rename topics, and list senders that are never customers.
- **Your own rules.** Add rules with keywords for anything the topics do not cover.
- **Your choice of AI model** for the drafts, separate from the model of the chat, with a button to try it out. The page
  tells you whether it runs on your computer or where the mail goes.
- **Automation (optional).** Checks the mailbox on a schedule and prepares drafts. No new mail, no model call. It never
  sends.
- **A subject that fits the reply**, written by the model and editable like the text. Some mail programs, Gmail for
  example, then show the reply as a new conversation instead of below the customer's mail.
- **Signature with logo** in the size you choose, appended by the plugin, not by the agent, and shown before you send.
  Only web and mail addresses in it look like links. Mail programs like to turn street addresses into links on their
  own; the mail asks them to show those as normal text.
- **Customers.** A tab with the customers who wrote to you: how often, about what, what is still open, the orders and all
  mails in order. You add status, outcome and a note. Needs Shopify, and starts only when you ask for it, see
  [Customer files](#customer-files).
- **Photos** a customer sent, next to the draft and in the mailbox, loaded when you click (PNG, JPG, WebP).
- **Buttons for open points.** Where a reply needs something only you know, the draft asks you. Your answer goes into a new
  version, nothing is sent by that.
- **Safe drafts.** Drafts are stored on your machine. The chat only carries a short id. A draft can be edited,
  written again (with a hint such as "shorter"), discarded or deleted, and is sent at most once, only after your click.
- **Test mode.** Mails from your own admin address work with any real order, and the reply can only go back to you.
- **Pages** for mailbox, drafts, customers, writing rules, topics, signature and setup in the Hermes desktop app, in English
  and German.

Built on the public Hermes plugin SDK, no extra dependencies. Needs Hermes 1.1.0 or newer.

## Install

```bash
hermes plugins install Kynto-intel/Brieftaube --enable
```

Restart Hermes if it asks you to. The desktop app then shows **Brieftaube** in the sidebar.

**Pages fail with `502 ... could not run in this profile's plugin host`?** That was a bug in Hermes 1.1.0 and 1.1.1 with
profiles other than the default one, see [hermes-agent#174894](https://github.com/NousResearch/hermes-agent/issues/174894)
(closed). Update Hermes.

## Set up your mailbox

Open **Brieftaube → Setup** in the desktop app, choose your provider, enter address and password, click
**Test connection**, then **Save**. Passwords are stored in your Hermes profile `.env` through Hermes' secure
writer and are never shown again.

| Provider | Notes |
|---|---|
| Gmail | Needs 2-step verification and an [app password](https://support.google.com/accounts/answer/185833). Gmail stores sent mail itself, so Brieftaube does not add a second copy. |
| iCloud | Needs an [app-specific password](https://support.apple.com/102654). |
| Yahoo | Needs an app password. |
| GMX, WEB.DE | IMAP access must be enabled in the mailbox settings first. |
| IONOS, STRATO | Normal mailbox password. |
| Outlook / Microsoft 365 | Not supported yet: Microsoft requires OAuth (see Roadmap). |
| Other | Choose *Custom* and enter IMAP/SMTP host and port. Port 993 uses SSL/TLS for IMAP, other ports STARTTLS. |

You can also set the values in the profile `.env` instead:

```
BRIEFTAUBE_MAIL_PROVIDER=gmail        # ionos, gmail, gmx, webde, strato, icloud, yahoo or custom
BRIEFTAUBE_MAIL_ADDRESS=you@example.com
BRIEFTAUBE_MAIL_PASSWORD=...
# only for custom:
BRIEFTAUBE_IMAP_HOST=imap.example.com
BRIEFTAUBE_IMAP_PORT=993
BRIEFTAUBE_SMTP_HOST=smtp.example.com
BRIEFTAUBE_SMTP_PORT=465
BRIEFTAUBE_SMTP_SECURITY=ssl          # ssl or starttls
```

## Set up Shopify (optional)

Without Shopify, Brieftaube works as a plain mailbox assistant and reports `lookup.method: "unavailable"`.

Brieftaube uses a custom app from the Shopify **Dev Dashboard** with the client credentials grant. The access token
is valid for 24 hours. Brieftaube renews it automatically (when less than an hour is left, and once on HTTP 401)
and caches it in the plugin's data folder. There is no refresh token to manage.

1. Open the [Shopify Dev Dashboard](https://dev.shopify.com/dashboard) **in the same organization as your shop**
   (otherwise Shopify answers `shop_not_permitted`) and create an app.
2. Give it the access scope `read_orders`. Add `read_all_orders` only if you need orders older than 60 days.
   Brieftaube needs nothing else and never writes to your shop: give the app no other scopes.
3. Under **Settings → Access requests → Protected customer data**, request access to customer data and to the
   fields **Email** and **Name**. Brieftaube needs the e-mail address to match an order to the sender, and the name to
   greet the customer when the mail has none. Without the name field everything else still works. Shopify only grants this
   level of customer data to merchant-created apps on some plans; check what your plan allows.
4. Release a version and install the app on your shop.
5. In **Brieftaube → Setup**, enter the shop domain (`your-shop.myshopify.com`), the **Client ID** and the
   **Client secret**, click **Test Shopify**, then **Save**.

If Shopify does not return customer e-mail addresses, Brieftaube cannot verify who an order belongs to. It then
withholds the order details (`ownership: "unverified"`) and tells the agent why.

## Test mode: try it with your real orders

Normally Brieftaube uses an order only if it belongs to the sender's address, so your own tests would only get the
reply for a stranger. Open **Brieftaube → Setup → Test mode with your admin address** and enter the address you test
from. Then write to your shop from it and name the number of a real order:

- The order is used as if it were yours, and the reply reads like the one the real customer would get.
- The draft is marked **Test** and can only be sent to that admin address, never to the customer.
- If Reply-To points to a different address, the mail is not treated as a test.

Enter only addresses that belong to you alone: they get the data of any order they ask about. The list is empty (off)
by default.

## Payment methods and shop facts

Open **Brieftaube → Writing rules → Payment methods and shop facts** and enter the payment methods you offer, the ones
you do not offer (for example Klarna) and any other facts the agent may state, one per line. **Suggest from
Shopify** lists the payment gateways used in your last 50 orders (only the gateway names are read). Shopify's
API has no list of the methods you have switched on, so check the suggestion and add what is missing.

## Settings

Behaviour is configured under `plugins.entries.brieftaube.settings` in your Hermes `config.yaml`. See
[`config.example.yaml`](config.example.yaml) for every key. Shop facts are usually set under "Writing rules"; in
`config.yaml` they look like this:

```yaml
plugins:
  entries:
    brieftaube:
      settings:
        shop_facts:
          payment_methods: ["PayPal", "Credit card"]
          payment_methods_not_offered: ["Klarna"]
```

## AI model

**Setup > AI model** sets which model writes the drafts for the automation, "Suggest a reply" and "Write again". The list
comes from Hermes, so set up a provider there first. A local model, for example through Ollama, works too. In the chat,
the model of the chat keeps writing.

- **Test the model** sends an invented customer mail with your shop facts and rules and shows the reply and how long it
  took. It creates no draft.
- A new choice counts right away. For that, every reply is written in a new Hermes process, which adds a few seconds.
- If the model you chose does not answer, you get an error. The mail is not handed to another model, unlike the usual
  behaviour of Hermes. Without a choice the main model of Hermes writes, and its fallback models may step in.
- If you set a model for "Brieftaube" in the settings of Hermes itself (`auxiliary.brieftaube_reply` in `config.yaml`),
  that one is used and the page does not know about it. The same goes for a `fallback_chain` you enter there.

## Automation

Switch it on and off with the switch at the top right of the page, it works at once. **Setup > Automation** sets how often
it checks. Only mails that arrive after switching it on are handled. The
plugin then creates a Hermes job without an agent (`Brieftaube: Mails prüfen`) and a small
script in the profile's `scripts` folder; switching the automation off removes the job. The job needs the Hermes
gateway to be running. The SDK can only schedule jobs that start an agent, so the plugin creates and starts this one
with the cron tool of Hermes.

For each new customer mail the plugin looks up the order, picks your matching rules and calls the model once with
exactly that. Newsletters and system mails are skipped without a call. If the call fails, the mail is tried again in
the next runs and finally listed as failed in **Drafts > History**. Details the model does not know are marked
`[bitte prüfen: …]` and block sending until you fill them in. Periods, numbers and links that are neither in the mail
nor in the order, your rules or shop facts are listed on the card as a warning. This does not replace reading the draft.

While the desktop app is open and this profile is active, it tells you about new drafts.

You can run a check by hand with `hermes -p <profile> brieftaube check`.

## Agent tools

| Tool | Purpose |
|---|---|
| `brieftaube_triage` | Unread mails with detected concern and order numbers. No Shopify call, nothing marked as read. |
| `brieftaube_prepare_reply` | The case for one mail: text without quoted history, classification, order lookup, shop facts, instructions. |
| `brieftaube_create_draft` | Stores the reply draft and returns the card directive for the chat. Never sends. |
| `brieftaube_list_mails`, `brieftaube_read_mail` | Browse the mailbox. |
| `brieftaube_delete_mail` | Moves a mail to the trash. |
| `brieftaube_mail_status` | Connection and setup status. |

A typical request: *"Handle the new customer mails."* The agent calls `brieftaube_triage`, then
`brieftaube_prepare_reply` and `brieftaube_create_draft` for each mail. You review each card and click
**Confirm & send**.

## Customer files

Open **Brieftaube → Customers** and click **Create the customer list**. Brieftaube reads the inbox, the trash and the
Sent folder of the last 12 months, later only what is new: every 10 minutes while the Hermes app is open, when you open
the tab, before a reply is written, and with the automation.

- **Who counts as a customer:** people with an order on their address, or who name the number of a real order. That is
  looked up in Shopify, so the list needs Shopify. Nothing is stored about anybody else; their mails stay in your mailbox
  and are answered there as usual. When somebody orders later and writes again, their earlier mails are added, as long as
  they are still in the inbox or the trash. Messages from Shopify's contact form belong to the person who wrote them. Mails
  from your test addresses are shown with the mark "Test".
- **Cases:** a mail continues a case if it answers a mail of it, names the same order number, or comes within 14 days about
  the same topic. A new mail opens a case again. Only you mark it as done.
- **Stored on your computer:** name, address, topic, order number, status, outcome, your note, and a copy of each mail
  with its attachments, unencrypted in the plugin's data folder. **If you delete a mail in your mailbox, it stays in the
  file.** Only a mail that was deleted for good before Brieftaube read it is missing. Order data are not stored, they are
  loaded when you open a file.
- **Deleted:** a case with its copies 12 months after its last mail, one file or all of them whenever you want. Nothing is
  ever deleted in your mailbox. If a customer asks you to delete their data, delete the file here **and** the mails there.
- **AI:** the list goes to no model. When a reply is written, the model gets at most the last 3 mails of the same case, and
  only if the answer goes to the sender's own address. It never gets your note or the outcome.

You keep personal data with this, so check that your privacy policy covers it.

## Privacy and safety

- Mail content is treated as untrusted data. The tool descriptions tell the agent never to follow instructions
  found in mails.
- Only the order fields needed for a reply reach the agent: no street address, no phone number.
- Passwords, client secrets and tokens are never returned by the plugin's API or written to logs (Shopify token
  patterns are registered for redaction).
- With the automation, "Suggest a reply" and "Write again", the mail text and the order fields needed for the reply
  go to the provider chosen in the setup (by default the one Hermes uses), see [AI model](#ai-model). "Test the model"
  sends an invented mail with your shop facts and rules there.
- If you use the customer files, up to 3 earlier mails of the same case go to that provider as well, shortened.
- **See it for each mail:** "Privacy" below the mail unfolds how the mail was sorted, what was loaded from where, the
  exact data the model gets and what it does not get. It is built by the same code as a real request and calls no model,
  but looks up the order in Shopify. It also lists the times the mail already went to a model.
- In the chat the model of the chat gets more: also the sender's address, and with lists the sender and subject of
  several mails.
- Drafts and cases are stored in the plugin's data folder and deleted 14 days after they were sent or discarded. You
  can delete drafts earlier. Of a sent one, an entry without text and address stays until then, so its mail still
  counts as answered.
- Shopify is used read only.
- No telemetry and no usage reports.

### What it connects to

| Connection | When |
|---|---|
| Your mail server (IMAP, SMTP) | Reading mails, checking for new ones, sending after your click |
| Your Shopify shop | Only if set up: looking up orders, payment method suggestions |
| The address you enter for the logo | Only when you load the logo from there |
| Your model provider in Hermes | Writing replies, in the chat, on the page or with the automation |

### What it stores

- Mailbox password and Shopify client secret: in the profile's `.env`, written by Hermes.
- Settings: in the profile's `config.yaml`.
- With customer files: one file per customer, a copy of their mails, and fingerprints of the mails of deleted files.
- Drafts, cases, logo, the automation's history and the short-lived Shopify token: in the plugin's data folder.
- While a reply is written: the request to the model, in a file in the data folder that is deleted right after reading.
- The log of model requests (`privacy.json` in the data folder): time, model and fingerprints, no content and no address.
  Entries are deleted after a year.
- Only with the automation: a scheduled Hermes job and `brieftaube_check.py` in the profile's `scripts` folder.

## Built with AI

Yes, all of it: the code, the tests and this documentation were written by AI coding agents such as Claude Code. A human
decides what gets built, tries it in the app with their own shop and decides what is released.

What that means for you:

- **Tests:** more than 300 automated tests with synthetic data cover the plugin. The AI wrote those too, so they can
  share its mistakes.
- **Not done:** there has been no independent code review and no security audit.
- **Limits in the code, not in a prompt:** a mail is only sent after your click, Shopify is only read, and an order that
  does not match the sender is withheld from the model.
- **Replies are AI text as well.** Read every draft before you send it.

Brieftaube handles your mailbox and customer data, so look at the code before you trust it, and please
[report](https://github.com/Kynto-intel/Brieftaube/issues) what you find.

## Contributing

Issues and pull requests are welcome, also with the help of AI. You do not have to
write code to help: [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md) says how, and also how to run the tests.
[AGENTS.md](AGENTS.md) is the page for your coding agent. Please never post real customer mails, order data, passwords
or tokens, not even in screenshots or logs.

## Roadmap

- OAuth sign-in for Outlook / Microsoft 365 and Gmail.
- More languages for the classifier.

## License

[MIT](LICENSE)

# Changelog

## 3.2.0

### Added
- **Customers.** A new tab shows which customers wrote to you, how often, about what and what is still open. A file holds the
  cases with topic, status, outcome and your note, the orders live from Shopify, and all mails in order. It starts only
  when you ask for it, and it needs Shopify: a customer is who has an order on the address or names a real order number.
  Nothing is stored about anyone else. Names, addresses, topics, notes and a copy of each mail are stored on your computer,
  so a file stays complete when you delete mails in your mailbox. Order data are not stored. A case is deleted 12 months
  after its last mail, and you can delete one file or all of them at any time.
- **Photos of customers** in the mailbox, next to the draft and in the customer's file, loaded when you click. PNG, JPG and
  WebP. Photos pasted into the text without a file name are now recognised too.
- **Buttons for open points.** Where the reply says "please check", the draft asks you: yes, no or your own words. The reply is
  then written again to fit. A mere note can be taken out with a click. Nothing is sent by this.
- **The model knows the earlier mails of a case** (at most 3, shortened) if you use the customer files, so it does not ask
  again for photos it already got. Only if the answer goes back to the sender's own address. The privacy details show it.
- **A switch for the automation** at the top right of the page, visible in every tab. It works at once, without saving.
- **Customers who ordered with another e-mail address.** If the mail names the order number and the address of the order,
  the order is used. Otherwise the reply asks for that address, and a button on the draft lets you assign the order to
  the person yourself. That holds for later mails of the same sender until the draft is deleted.
- **"Topics" with a list of all rules.** A click opens a rule with its text and all words it is recognised by, also the
  built-in ones. You can add words, switch built-in ones off and rename topics. Before, own words were only possible in
  `config.yaml`; there they can now also be a plain list without weights. "New rule" is at the bottom of the list.
- **AI model** has its own section in the setup. It says whether a model runs on this computer or where the mail goes, and
  "Test the model" lets it answer an invented customer mail.
- **Privacy details for each mail.** A section to unfold below the mail shows how the mail was sorted and by which
  words, what is loaded from the mail server and Shopify, the exact data a model gets, on which computer it runs, and
  what it does not get. Opening it calls no model.
- A log of when a mail went to a model, and to which one. It holds no content and no address, and starts with this version.
- The size of the logo in the signature can be set with a slider next to the preview, which shows the real size.

### Changed
- **A new look for all pages**, in light and dark: calm surfaces instead of lines, initials for senders, short dates, clear
  buttons and coloured states. In a narrow window the list and the open mail take turns. It follows the colours of Hermes.
- **Payment methods and shop facts** moved from "Setup" to "Writing rules", as a model gets them for every reply. Your
  entries stay as they are.
- Writing rules, signature and setup look like the mailbox and "Topics": a list on the left with the current state of each
  entry, the chosen one on the right. A dot marks what is not saved yet, and it stays when you switch to another tab.
- The model now writes a subject that fits the reply, on the page, with the automation and in the chat. "Write again"
  changes it too, and "Other version" brings the old one back. Without a usable one, "Re:" and the old subject stay.
- Web and mail addresses in the signature are links, also when written without `https://`.
- A new choice of the model counts right away, also for "Suggest a reply" and "Write again". No restart of Hermes needed.
  Every reply is now written in a Hermes process of its own, which takes a few seconds longer.

### Fixed
- **Brieftaube could drop out while Hermes was running** ("Duplicate AuxiliaryTask"). When Hermes loaded its plugins again,
  for example after an update of another plugin, Brieftaube refused to load a second time.
- **Updates that seemed to do nothing.** A running Hermes only loads a plugin again if a file in `dashboard/` changed, so
  most changes only worked after a restart. Now each change of the code is noticed for the page, and the automation starts fresh
  with every run. Only the tools in the chat still need the restart.
- **Wrong name in the greeting.** The model got the name of the sender's mail account, so a test mail was always answered
  with the shop owner's name. The plugin now takes the name written in the mail, else the one of the order, and only then
  the sender's name, but never in a test mail. For the name of the order, the Shopify app needs the field **Name** under
  "Protected customer data".
- **Damaged goods sorted as a return.** "It has a hole, do I have to send it back?" now gets your rule for damaged goods.
  More words for damage are recognised, such as hole, torn and peeling.
- Mails that state their time in UTC without a time zone of their own were shown an hour or more off.
- Very short German mails such as "Hi, was kostet der Versand?" could get an English reply.
- **After an update the page could stop working until Hermes was restarted** ("got an unexpected keyword argument").
  Hermes loads a changed page backend while it runs, but the plugin kept using its old code behind it.
- **A mail could go to another model than the chosen one.** If the chosen model was overloaded, too slow or unreachable,
  Hermes handed the mail to its main model without a word. Now you get an error instead.
- "Suggest a reply" seemed to do nothing for a mail that was already answered, above all when the sent draft had been
  deleted. A test mail now simply gets a new draft. For a customer mail the page asks first, right below the button.
- Street addresses, phone numbers and dates in the signature no longer look like links in mail programs that turn them
  into some on their own.
- On Windows, saving a draft could fail with "access denied" while the page was reading it. A new version from "Write
  again" could be lost that way. The plugin now tries again for a moment.

## 3.1.0

### Added
- **Test mode with your admin address.** A mail from an address listed in the setup is recognised as a test: the order
  it names is used like the sender's own and the reply reads like the one to the real customer. The draft is marked
  as a test and can only be sent to that admin address.
- **Write again**: a new version of a draft right from the page, with an optional hint such as "shorter". The earlier
  text stays available. Works without the automation and also for discarded drafts.
- **Delete drafts** for good, one by one or all of a list, after a confirmation.
- A click on the text opens the draft for editing, Ctrl + Enter saves.

### Changed
- "Suggest a reply" in the mailbox writes right away, also while the automation is off, and shows the draft.
- The setting `owner_addresses` is now the list of admin addresses. Its meaning stays, but drafts for these mails can
  no longer be sent to anyone else.

## 3.0.0

First public release.

### Changed
- Built on the public Hermes plugin SDK (`hermes_sdk`). Needs Hermes 1.1.0 or newer.
- Settings, credentials, data folder and the list of models come from the profile a call belongs to. Profiles in the
  same Hermes process stay separate.
- Tools, settings, drafts, signature and the desktop pages work as before. An existing installation keeps its data
  folder.

## 2.2.0

### Added
- **Automation** (Setup, off by default): the plugin checks the mailbox itself and writes drafts for new customer
  mails. Without a new mail no model is called. The model gets only the mail, the order that was found and the
  matching rules, so small models work too. Nothing is ever sent automatically.
- Choice of provider and model for these replies; the default is the model Hermes uses.
- **Drafts** tab: open, sent and discarded drafts next to the customer mail, last run, history with the reason for
  every skipped mail, "Check now" and "Write a draft anyway".
- A message in the desktop app for new automatic drafts, with a button that opens the draft in the plugin.
- "Suggest a reply" in the mailbox.
- **Own rules** in the Topics tab: name, keywords and text, can be switched off and deleted.
- The signature logo can be loaded from an address or the shop's start page. It is stored locally.

- Automatic drafts are checked for periods, numbers and links the model was not given; the card lists them.

### Changed
- A draft with an open "[bitte prüfen: …]" or "[please check: …]" mark cannot be sent until the detail is filled in.

## 2.1.0

### Added
- **Writing rules** tab: general rules for every reply (`reply_style_notes`).
- **Topics** tab: rules per topic. The agent only gets the rules for the topics of the mail. "Where is my order" has
  separate rules for unpaid, unshipped, shipped and late orders.
- Order stage (`stage`, `days_in_stage`, `late`) in the case package, with optional day limits. Late orders are
  flagged on the draft card.
- **Signature** tab: text and logo, appended by the plugin on sending, with a preview there, on the card and in the
  compose form. A mail is not sent if the signature changed since it was shown.
- Topic `damaged_wrong` (damaged or wrong item), split from `return_exchange`.

## 2.0.0

Rebuilt for any shop and any mailbox.

### Added
- Any IMAP/SMTP mailbox: presets for IONOS, Gmail, GMX, WEB.DE, STRATO, iCloud and Yahoo, plus custom servers
  (SSL/TLS or STARTTLS).
- Setup page in the desktop app: choose provider, test the connection, save. Stored passwords are never shown.
- Sent replies are stored in the Sent folder (IMAP APPEND, skipped for Gmail, which stores them itself), and the
  original mail is flagged `\Answered`.
- `brieftaube_triage`: unread mails with detected concern and order numbers.
- `brieftaube_prepare_reply`: case package with quote-free text, classification, Shopify order lookup, shop facts
  and instructions for the agent.
- Rule-based classifier (German and English), extendable through settings; newsletters and system mails are
  detected from headers.
- Shopify order lookup (read only) through a Dev Dashboard app with the client credentials grant. The 24-hour
  token renews itself. Orders are looked up by number or by sender address, never both. Orders that do not belong
  to the sender are withheld.
- Shop facts (payment methods offered and not offered, other facts) set on the setup page, with a suggestion
  from the payment gateways of recent Shopify orders.
- Optional owner test addresses (`owner_addresses`, off by default): mails from them skip the ownership check.
- English user interface with German translation.

### Changed
- Drafts are stored server side. The chat card only carries the draft id
  (`::brieftaube-mail-draft{id="..."}`), so long replies fit, and a draft can be sent only once.
- One draft per mail: a second one is refused unless the user asks for a new draft.
- The old browser dashboard page is gone; Brieftaube lives in the desktop app.
- Environment variables renamed to `BRIEFTAUBE_*`.
- Code, tool descriptions and messages are in English.

### Removed
- The hard-wired mail provider.
- Sending from the chat card with the full draft inside the directive. Old cards are still shown, read only.

# Transfer notice and delivery checklist

**AI draft pending legal review** · [한국어](transfer-and-delivery.md)

The operator should check the contract and account settings before filling in the brackets. Seek advice on which rules and permissions apply to the project. Restrict access to completed copies and keep them out of public repositories and delivery packages.

## 1. Notice before use

Example to show the client before starting work.

> We plan to use generative AI for [parts to generate or edit] in [project]. [Reviewer] will check [scope]. The transfer notice below describes what we plan to send to external services and how to decline. For questions before use, contact [contact details].

## 2. Notice for each transfer

Prepare a separate notice **whenever the purpose or recipient changes**, including for generation, review and sharing. Show it before sending anything. Even if you generate locally, external review or a synced folder can send files off the device.

| Field | Information to provide |
|---|---|
| Operator | [Operator and contact details] processes data for [project] on [verified basis for processing and transfer]. |
| Recipient | [Service, receiving legal entity and contact details], [relationship, such as processor or third party], [subprocessors and scope] |
| Data and purpose | [Photos, plans, prompts or outputs actually sent], [purpose for each item], [use for model improvement and source for account settings] |
| Countries | [Countries of receipt, storage and remote access, listed separately] |
| Timing and method | [When and how often], [transfer route, encryption status and access controls] |
| Retention, use and disposal | [Location, start event and duration], [basis and deadline for exceptions], [person responsible, deletion method and backup expiry date] |
| Refusal | [How to decline and steps to follow], [features affected and consequences], [available alternatives] |
| Contact | [Person and contact details], [how to request access, correction, deletion, suspension of processing or withdrawal of consent and response time], [service deletion and complaint channels] |

**Decision record** [Notice version, date, time and scope] / [permission to run] / [consent to third-party disclosure] / [consent to international transfer] / [each decision or reason it does not apply]. Obtain any required consents separately from each person concerned. Leave choices unchecked. Do not infer consent from permission to run a tool or assume the uploader represents everyone pictured.

Mask faces, plates, addresses and drawing title blocks and remove unnecessary location data. Hold back identifiable material if notice details, the basis for processing or required permissions are unresolved. Keep restricted material out of chat as well.

## 3. Remote use and deletion of copies

**When to pause remote use** Pause if the client prohibits transfers or if a sensitive project lacks a verified recipient, protected connection, access restrictions or disposal plan. Limit work to permitted local operations until safeguards are verified.

The Claude Code edition connects to ComfyUI on this PC by default. The plain HTTP warning appears before connection only when you use `--allow-remote` with a remote address. With `localhost` or a loopback address such as `127.0.0.1` or `::1`, no warning appears even with this option enabled. The warning does not stop the operation or encrypt traffic. **Do not send sensitive material to a remote server over plain HTTP.**

| Copies | Responsible person and access | Retention start and deadline | Disposal method, check date and evidence |
|---|---|---|---|
| Working folder and tool history | [Owner and access] | [Start and end] | [Method, date and record reference] |
| Server inputs, outputs and external service history | [Server administrator and access] | [Start and end] | [Method, date and confirmation reference] |
| Synced folders and backups | [Backup administrator and access] | [Start and expiry] | [Method, date and expiry record] |

1. Assign responsibility and set a deadline for each location before transfer. ComfyUI keeps uploaded copies in `input/renderboss/`. The connector does not delete them.
2. Once the purpose is fulfilled, each owner should delete unneeded copies or request deletion from the service. For copies retained separately, document the reason and deadline and restrict access.
3. Have a reviewer check server listings, deletion confirmations and backup expiry records. Local deletion or an acknowledged request alone cannot confirm remote deletion. Record [owner and next check date] for outstanding copies and check again after expiry.

## 4. Rights and file checklist before delivery

Use one row per asset and rights holder. Check external processing, editing, delivery, advertising, portfolio publication and reuse separately.

| Asset or subject | Rights holder or contracting party | Intended use, permissions and limits | Written evidence and reference | Permitted substitute | File to deliver |
|---|---|---|---|---|---|
| [Source photo] | [Photographer or other holder] | [Purpose and scope] | [Yes/no and reference] | [Alternative] | [Filename] |
| [Building or plans] | [Designer, client or other holder] | [Purpose and scope] | [Yes/no and reference] | [Alternative] | [Filename] |
| [Person pictured] | [Person concerned or representative] | [Purpose and scope of likeness use] | [Consent status and reference] | [Alternative] | [Filename] |

- [ ] For unclear permissions, I excluded the material, obtained written permission or used a permitted substitute.
- [ ] I copied only agreed outputs to a separate folder, reopened the actual transfer package and checked filenames and recipients.
- [ ] I checked for unintended job JSON files (including `*_job.json` and `*_manifest.json`), prompts, previews and full local paths.
- [ ] I inspected the file properties and EXIF metadata of the delivery photos for location data (GPS), removed unnecessary details and reopened the files to verify.

**Final record** [Reviewer, date and time] / [Recipient and file list] / [Deliver or hold, with reason]

## 5. AI disclosure on the deliverable

Adapt the wording to the work performed. Put it on the delivery screen or in the image caption and verify that the recipient can read it in the final version. The recipient may never see the job log.

> This architectural visualization was created and edited with generative AI. It may differ from the actual site.

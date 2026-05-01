# Data Residency and Retention Policy (Template)

## 1. Purpose
This policy defines how the organization manages the geographic location (residency) and lifecycle (retention and deletion) of customer and business data in compliance with applicable laws, regulations, and contractual obligations.

## 2. Scope
This policy applies to all data stored, processed, or transmitted by the application, including but not limited to:
- Customer data
- Employee data
- Operational and audit logs
- Backups and archives

## 3. Data Residency
- **Primary Storage Location:** All production data is stored in [Azure region, e.g., East US, West Europe].
- **Backups:** Backups are stored in the same region as the primary data or in [list regions] for disaster recovery.
- **Vendor Integrations:** Data sent to third-party vendors (e.g., Stripe, Microsoft Azure Marketplace) is subject to their residency policies.
- **Cross-border Transfers:** Any transfer of data outside the primary region is logged and performed in compliance with applicable regulations (e.g., GDPR, HIPAA).

## 4. Data Retention
- **Active Data:** Customer and operational data is retained for as long as the customer account is active and for [X] years after account closure, unless otherwise required by law or contract.
- **Backups:** Backups are retained for [Y] days/months and then securely deleted.
- **Audit Logs:** Audit and access logs are retained for [Z] months for security and compliance purposes.
- **PHI/PII:** Data classified as PHI or PII is retained and deleted in accordance with HIPAA, GDPR, or other applicable regulations.

## 5. Data Deletion and Destruction
- **Customer Requests:** Data is deleted upon verified customer request, subject to regulatory and contractual requirements.
- **End of Retention:** Data is securely deleted or destroyed at the end of its retention period using industry-standard methods.
- **Unrecoverable Deletion:** Deleted data is rendered unrecoverable from all systems, including backups, within [N] days.

## 6. Exceptions
Any exceptions to this policy must be documented and approved by the Data Protection Officer or equivalent authority.

## 7. Review and Updates
This policy is reviewed at least annually and updated as needed to reflect changes in law, regulation, or business practices.

---

*This template is a starting point and should be customized for your organization's specific requirements and legal review.*

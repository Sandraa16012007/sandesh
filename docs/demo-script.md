# SANDESH Milestone 1 Demonstration Script

This script walks through a complete end-to-end demonstration of the SANDESH platform, verifying core capabilities using pre-configured synthetic demo data.

---

## Prerequisites & Environment Setup

1. **Start all infrastructure services**:
   ```bash
   docker compose up -d
   ```
2. **Apply migrations and seed master data**:
   ```bash
   docker compose exec backend python manage.py migrate
   docker compose exec backend python manage.py populate_masters
   docker compose exec backend python manage.py create_initial_admin
   ```
3. **Start the frontend application**:
   ```bash
   cd frontend
   npm run dev
   ```
4. **Open your browser**:
   Navigate to `http://localhost:3000/login`.

---

## Demonstration Steps

### Step 1: System Authentication & Role Verification
1. Log in as Administrator:
   - **Email**: `admin@sandesh.gov.in`
   - **Password**: `SandeshAdmin2026!`
2. You will be redirected to `/dashboard`.
3. Check the **SYSTEM STATUS** widget in the bottom-left sidebar:
   - App: Online (Green)
   - DB: Connected (Teal)
   - Redis: Healthy (Teal)
4. Verify top-level KPIs display live numbers aggregated from the database.

---

### Step 2: Audience Ingestion & Contact Masking
1. Click **Audience** in the sidebar.
2. Observe the audience members directory.
3. Test Contact Masking:
   - Log in as a Communication Team member (`comm@sandesh.gov.in` or create one in `/users`).
   - Phone numbers appear as `+91 98*** **321` and emails as `r***@domain.in`.
4. Click **Import CSV**:
   - Upload sample CSV (format: `first_name`, `last_name`, `email`, `phone`, `date_of_birth`, `gender`, `preferred_language`, `state`, `district`).
   - Notice the dry-run validation preview.
   - Click **Run Import**. The background Celery worker processes records with progress reporting.

---

### Step 3: Audience Segmentation (Dynamic Rule Builder)
1. Click **Segments** in the sidebar.
2. Click **New segment**:
   - **Name**: "Maharashtra Hindi & Marathi Speakers"
   - **Description**: "Targeted regional public health awareness audience"
3. In Demographics:
   - Select Language: Hindi, Marathi.
   - Age range: 25 to 65.
4. In Location:
   - Select State: Maharashtra.
5. Observe the **Live Preview Panel** on the right side:
   - Watch the matching eligible count, channel reach breakdown (Email, SMS, WhatsApp), and language distribution update reactively.
6. Click **Save segment**.
7. Test Archival & Restoration:
   - Return to the Segments table.
   - Click **Archive** on a segment -> Confirm.
   - Switch to the **Archived Segments** tab -> The segment is listed with an "Archived" badge.
   - Click **Restore** -> Confirm -> Segment moves back to **Active Segments**.

---

### Step 4: Multilingual Message Templates & Placeholder Engine
1. Click **Templates** in the sidebar.
2. Click **Create Template**:
   - **Name**: "Monsoon Health Advisory — Hindi"
   - **Category**: "Public Health"
   - **Language**: Hindi (`hi`)
   - **Channel hint**: "Email"
   - **Subject**: "स्वास्थ्य सूचना: {{campaign_title}} के संबंध में"
   - **Content**:
     ```text
     नमस्ते {{recipient_name}},

     {{department}} की ओर से मानसून जन-स्वास्थ्य सूचना जारी की गई है।
     आपके जिले {{district}} ({{state}}) में विशेष सतर्कता बरती जा रही है।

     अधिक जानकारी के लिए संपर्क करें: {{contact_info}}।
     ```
3. Observe the live character counts, SMS segment approximation, and the **Live Preview** panel personalized with recipient values.
4. Click **Save Template**.
5. Test Duplication:
   - In the Templates table, click **Duplicate** on the newly created template.
   - A new template named "Monsoon Health Advisory — Hindi (Copy)" is created.

---

### Step 5: Campaign Creation, Template Linkage & Immutable Approval
1. Click **Campaigns** in the sidebar.
2. Click **Create Campaign**:
   - **Title**: "Monsoon Health Awareness 2026"
   - **Category**: "Public Health"
   - **Objectives**: "Educate citizens on seasonal health precautions."
   - **Target Segment**: Select "Maharashtra Hindi & Marathi Speakers".
   - **Dates**: Select tomorrow for start date and next week for end date.
3. Click **Save Campaign**.
4. In the Campaign Detail view, open the **Templates** tab:
   - Click **Add Template**.
   - Notice the template picker is pre-filtered to Public Health templates.
   - Link the Hindi template. It automatically becomes the Default Language template.
5. Click **Preview Campaign Message**:
   - Select the linked template and choose a sample recipient from the campaign's eligible segment.
   - View the fully resolved personalized email subject and content.
6. Submit for Approval:
   - Click **Submit for Approval** in the top action bar.
   - Campaign status transitions from `DRAFT` to `PENDING_APPROVAL`.
7. Approve Campaign:
   - As an Administrator or Campaign Manager, click **Approve Campaign**.
   - Status updates to `APPROVED`.
   - **Immutable Snapshot**: The campaign's audience count and template content/subject are atomically frozen. Subsequent edits or deactivations of the source template do not alter the approved campaign's message.


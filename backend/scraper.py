"""
Documentation Scraper Module
Crawls docs.automationanywhere.com, extracts structured content,
chunks text into 200-400 word segments, and stores as JSON.
"""

import json
import re
import time
import hashlib
import logging
from typing import List, Dict, Optional, Set
from urllib.parse import urljoin, urlparse
from pathlib import Path

import httpx
from bs4 import BeautifulSoup, Comment

from config import (
    BASE_URL, MAX_PAGES, SCRAPE_DELAY,
    CHUNK_SIZE_MIN, CHUNK_SIZE_MAX, DOCS_FILE, DATA_DIR
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DocumentationScraper:
    """
    Scrapes Automation Anywhere documentation and produces
    structured, chunked JSON output for the search engine.
    """

    def __init__(self):
        self.visited_urls: Set[str] = set()
        self.documents: List[Dict] = []
        self.failed_urls: List[str] = []
        self.client = httpx.Client(
            timeout=30.0,
            follow_redirects=True,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                              "AppleWebKit/537.36 (KHTML, like Gecko) "
                              "Chrome/120.0.0.0 Safari/537.36"
            }
        )

    def _normalize_url(self, url: str) -> str:
        """Normalize URL by removing fragments and query params."""
        parsed = urlparse(url)
        return f"{parsed.scheme}://{parsed.netloc}{parsed.path}".rstrip("/")

    def _is_valid_doc_url(self, url: str) -> bool:
        """Check if URL belongs to the documentation domain."""
        parsed = urlparse(url)
        if parsed.netloc and "docs.automationanywhere.com" not in parsed.netloc:
            return False
        # Skip non-documentation URLs
        skip_patterns = [
            ".pdf", ".zip", ".exe", ".png", ".jpg", ".gif",
            ".svg", ".css", ".js", "mailto:", "javascript:",
            "#", "login", "signup", "account"
        ]
        return not any(p in url.lower() for p in skip_patterns)

    def _clean_html(self, soup: BeautifulSoup) -> BeautifulSoup:
        """Remove unwanted HTML elements (nav, footer, scripts, etc.)."""
        # Remove non-content elements
        for tag in soup.find_all([
            "nav", "footer", "header", "script", "style",
            "noscript", "iframe", "form", "button"
        ]):
            tag.decompose()

        # Remove HTML comments
        for comment in soup.find_all(string=lambda text: isinstance(text, Comment)):
            comment.extract()

        # Remove elements with common non-content classes
        for selector in [
            ".sidebar", ".navigation", ".breadcrumb", ".footer",
            ".header", ".menu", ".nav", ".toc", ".feedback",
            "[role='navigation']", "[role='banner']"
        ]:
            for el in soup.select(selector):
                el.decompose()

        return soup

    def _extract_content(self, soup: BeautifulSoup, url: str) -> Optional[Dict]:
        """
        Extract structured content from a documentation page.
        Returns dict with title, headings, paragraphs, code_blocks, url.
        """
        soup = self._clean_html(soup)

        # Extract title
        title = ""
        title_tag = soup.find("h1") or soup.find("title")
        if title_tag:
            title = title_tag.get_text(strip=True)

        # Extract main content area
        main_content = (
            soup.find("main") or
            soup.find("article") or
            soup.find(class_=re.compile(r"content|main|body", re.I)) or
            soup.find("div", {"role": "main"}) or
            soup.body
        )

        if not main_content:
            return None

        # Extract headings
        headings = []
        for h in main_content.find_all(["h1", "h2", "h3", "h4"]):
            text = h.get_text(strip=True)
            if text:
                headings.append({"level": h.name, "text": text})

        # Extract paragraphs
        paragraphs = []
        for p in main_content.find_all(["p", "li", "td", "dd"]):
            text = p.get_text(strip=True)
            if text and len(text) > 20:  # Filter out tiny snippets
                paragraphs.append(text)

        # Extract code blocks
        code_blocks = []
        for code in main_content.find_all(["pre", "code"]):
            text = code.get_text(strip=True)
            if text and len(text) > 10:
                code_blocks.append(text)

        # Combine all text content
        full_text = " ".join(paragraphs)
        if not full_text or len(full_text.split()) < 30:
            return None  # Skip pages with too little content

        return {
            "title": title,
            "url": url,
            "headings": headings,
            "paragraphs": paragraphs,
            "code_blocks": code_blocks,
            "full_text": full_text
        }

    def _chunk_document(self, doc: Dict) -> List[Dict]:
        """
        Split document into chunks of 200-400 words.
        Each chunk retains metadata (title, url, headings).
        """
        words = doc["full_text"].split()
        chunks = []

        if len(words) <= CHUNK_SIZE_MAX:
            # Document is small enough to be a single chunk
            chunk_id = hashlib.md5(doc["full_text"][:200].encode()).hexdigest()[:12]
            chunks.append({
                "id": chunk_id,
                "title": doc["title"],
                "url": doc["url"],
                "content": doc["full_text"],
                "headings": doc["headings"],
                "code_blocks": doc["code_blocks"],
                "word_count": len(words)
            })
        else:
            # Split into overlapping chunks
            chunk_size = 300  # Target chunk size in words
            overlap = 50     # Word overlap between chunks
            start = 0

            while start < len(words):
                end = min(start + chunk_size, len(words))
                chunk_text = " ".join(words[start:end])
                chunk_id = hashlib.md5(chunk_text[:200].encode()).hexdigest()[:12]

                chunks.append({
                    "id": chunk_id,
                    "title": doc["title"],
                    "url": doc["url"],
                    "content": chunk_text,
                    "headings": doc["headings"],
                    "code_blocks": doc.get("code_blocks", []),
                    "word_count": end - start
                })

                start = end - overlap  # Overlap for context continuity
                if end >= len(words):
                    break

        return chunks

    def _extract_links(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """Extract all valid documentation links from a page."""
        links = []
        for a in soup.find_all("a", href=True):
            url = urljoin(base_url, a["href"])
            url = self._normalize_url(url)
            if self._is_valid_doc_url(url) and url not in self.visited_urls:
                links.append(url)
        return links

    def _deduplicate(self, chunks: List[Dict]) -> List[Dict]:
        """Remove duplicate chunks based on content hash."""
        seen = set()
        unique = []
        for chunk in chunks:
            content_hash = hashlib.md5(chunk["content"].encode()).hexdigest()
            if content_hash not in seen:
                seen.add(content_hash)
                unique.append(chunk)
        return unique

    def scrape(self, start_url: Optional[str] = None) -> List[Dict]:
        """
        Main scraping entry point. Crawls documentation site
        starting from the given URL, extracts and chunks content.
        Returns list of document chunks.
        """
        start_url = start_url or BASE_URL
        urls_to_visit = [start_url]
        all_chunks = []

        logger.info(f"Starting scrape from {start_url} (max {MAX_PAGES} pages)")

        while urls_to_visit and len(self.visited_urls) < MAX_PAGES:
            url = urls_to_visit.pop(0)
            normalized = self._normalize_url(url)

            if normalized in self.visited_urls:
                continue

            self.visited_urls.add(normalized)

            try:
                logger.info(f"Scraping [{len(self.visited_urls)}/{MAX_PAGES}]: {normalized}")
                response = self.client.get(normalized)

                if response.status_code != 200:
                    self.failed_urls.append(normalized)
                    continue

                soup = BeautifulSoup(response.text, "lxml")

                # Extract content
                doc = self._extract_content(soup, normalized)
                if doc:
                    chunks = self._chunk_document(doc)
                    all_chunks.extend(chunks)
                    logger.info(f"  → Extracted {len(chunks)} chunks from: {doc['title'][:60]}")

                # Extract links for crawling
                new_links = self._extract_links(soup, normalized)
                urls_to_visit.extend(new_links)

                time.sleep(SCRAPE_DELAY)  # Respectful scraping

            except Exception as e:
                logger.error(f"  → Error scraping {normalized}: {e}")
                self.failed_urls.append(normalized)

        # Deduplicate
        all_chunks = self._deduplicate(all_chunks)

        logger.info(f"\nScraping complete:")
        logger.info(f"  Pages visited: {len(self.visited_urls)}")
        logger.info(f"  Chunks created: {len(all_chunks)}")
        logger.info(f"  Failed URLs: {len(self.failed_urls)}")

        return all_chunks

    def save(self, chunks: List[Dict]) -> Path:
        """Save chunks to JSON file."""
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(DOCS_FILE, "w", encoding="utf-8") as f:
            json.dump(chunks, f, indent=2, ensure_ascii=False)
        logger.info(f"Saved {len(chunks)} chunks to {DOCS_FILE}")
        return DOCS_FILE

    def load(self) -> List[Dict]:
        """Load chunks from JSON file."""
        if DOCS_FILE.exists():
            with open(DOCS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        return []

    def close(self):
        """Close HTTP client."""
        self.client.close()


def run_scraper():
    """CLI entry point for running the scraper."""
    scraper = DocumentationScraper()
    try:
        chunks = scraper.scrape()
        if chunks:
            scraper.save(chunks)
        else:
            logger.warning("No chunks were extracted. Using sample data.")
            _create_sample_data()
    except Exception as e:
        logger.error(f"Scraper failed: {e}. Using sample data.")
        _create_sample_data()
    finally:
        scraper.close()


def _create_sample_data():
    """Create sample documentation data for development/demo."""
    sample_docs = [
        {
            "id": "aa_overview_001",
            "title": "Automation Anywhere Overview",
            "url": "https://docs.automationanywhere.com/bundle/enterprise-v2019/page/enterprise-cloud/topics/aae-overview.htm",
            "content": "Automation Anywhere is a leading Robotic Process Automation (RPA) platform that enables organizations to automate business processes. The platform provides a comprehensive suite of tools for building, deploying, and managing software bots that mimic human actions. Automation Anywhere's cloud-native, web-based platform offers intelligent automation capabilities including RPA, artificial intelligence (AI), machine learning, and analytics. The platform supports attended and unattended automation, allowing bots to work alongside humans or independently. Key components include the Control Room for centralized management, Bot Creator for building automations, and Bot Runner for executing bots. The platform supports integration with various enterprise applications, databases, and cloud services.",
            "headings": [{"level": "h1", "text": "Automation Anywhere Overview"}],
            "code_blocks": [],
            "word_count": 110
        },
        {
            "id": "aa_control_room_002",
            "title": "Control Room Architecture",
            "url": "https://docs.automationanywhere.com/bundle/enterprise-v2019/page/enterprise-cloud/topics/control-room/cloud-control-room-architecture.htm",
            "content": "The Control Room is the central server component of Automation Anywhere that acts as the command center for managing and orchestrating your entire digital workforce. It provides a web-based interface for administrators and users to create, deploy, schedule, and monitor bots. The Control Room manages user roles and permissions, audit logs, credential vault for secure credential management, and workload management for distributing bot tasks across multiple Bot Runners. The architecture is designed for high availability and scalability, supporting cloud and on-premises deployments. Control Room features include bot lifecycle management, real-time dashboard monitoring, centralized credential management through the Credential Vault, role-based access control (RBAC), and comprehensive audit logging for compliance and governance.",
            "headings": [{"level": "h1", "text": "Control Room Architecture"}, {"level": "h2", "text": "Key Features"}],
            "code_blocks": [],
            "word_count": 118
        },
        {
            "id": "aa_bot_creator_003",
            "title": "Creating Your First Bot",
            "url": "https://docs.automationanywhere.com/bundle/enterprise-v2019/page/enterprise-cloud/topics/bot-creator/getting-started.htm",
            "content": "To create your first bot in Automation Anywhere, follow these steps: Step 1: Log in to the Control Room and navigate to the Automation section. Step 2: Click 'Create a Bot' and provide a name and description for your bot. Step 3: Use the drag-and-drop interface to add actions from the Actions palette. Common actions include opening applications, clicking buttons, entering text, reading data from files, and interacting with web browsers. Step 4: Configure each action with the required parameters such as window titles, element selectors, and data variables. Step 5: Use variables to store and manipulate data throughout the bot's execution. Variables can be of types: String, Number, Boolean, DateTime, List, Dictionary, and Record. Step 6: Add error handling using Try-Catch blocks to handle exceptions gracefully. Step 7: Test your bot using the 'Run' button in the Bot Creator interface. Step 8: Save and deploy your bot to the Control Room for scheduling and management.",
            "headings": [{"level": "h1", "text": "Creating Your First Bot"}, {"level": "h2", "text": "Step-by-Step Guide"}],
            "code_blocks": [],
            "word_count": 165
        },
        {
            "id": "aa_variables_004",
            "title": "Working with Variables",
            "url": "https://docs.automationanywhere.com/bundle/enterprise-v2019/page/enterprise-cloud/topics/bot-creator/variables.htm",
            "content": "Variables in Automation Anywhere are used to store and manipulate data during bot execution. The platform supports several variable types: String variables store text data, Number variables store numeric values (integers and decimals), Boolean variables store true/false values, DateTime variables store date and time information, List variables store ordered collections of items, Dictionary variables store key-value pairs, and Record variables store structured data from databases and Excel files. You can create user-defined variables or use system variables provided by the platform. System variables include system date/time, machine name, user name, and more. Variables can be passed between parent and child bots for modular automation design. Best practices include using descriptive variable names, initializing variables with default values, and properly scoping variables to avoid conflicts in complex automations.",
            "headings": [{"level": "h1", "text": "Working with Variables"}, {"level": "h2", "text": "Variable Types"}, {"level": "h2", "text": "Best Practices"}],
            "code_blocks": [],
            "word_count": 135
        },
        {
            "id": "aa_error_handling_005",
            "title": "Error Handling in Bots",
            "url": "https://docs.automationanywhere.com/bundle/enterprise-v2019/page/enterprise-cloud/topics/bot-creator/error-handling.htm",
            "content": "Error handling is critical for building robust bots in Automation Anywhere. The platform provides Try-Catch-Finally blocks for structured exception handling. The Try block contains the main automation logic that might throw errors. The Catch block handles specific exceptions and can include recovery logic such as retrying failed operations, logging errors, sending notifications, or executing alternative workflows. The Finally block executes cleanup code regardless of whether an error occurred. Common error types include application not found errors, element not found errors, timeout errors, file access errors, and network connectivity errors. Best practices for error handling include: implementing retry logic with exponential backoff for transient failures, logging detailed error information for debugging, using specific exception types rather than generic catches, notifying administrators about critical failures, and implementing graceful degradation strategies. The platform also supports error screenshots for debugging visual automation failures.",
            "headings": [{"level": "h1", "text": "Error Handling in Bots"}, {"level": "h2", "text": "Try-Catch-Finally"}, {"level": "h2", "text": "Best Practices"}],
            "code_blocks": [],
            "word_count": 147
        },
        {
            "id": "aa_api_task_006",
            "title": "API Task Integration",
            "url": "https://docs.automationanywhere.com/bundle/enterprise-v2019/page/enterprise-cloud/topics/aae-client/bot-creator/using-the-api-task.htm",
            "content": "API Task in Automation Anywhere enables bots to interact with REST and SOAP web services. You can make HTTP requests including GET, POST, PUT, PATCH, and DELETE methods. Configuration includes setting the endpoint URL, request headers, authentication (Basic, OAuth2, API Key), request body (JSON, XML, form data), and response handling. The API Task supports variable substitution in URLs and request bodies, allowing dynamic endpoint construction. Response data can be parsed and stored in variables for downstream processing. Error handling for API Tasks should include checking HTTP status codes, implementing timeout handling, and validating response data. API Tasks are essential for integrating bots with enterprise systems, cloud services, and third-party applications. Common use cases include fetching data from CRM systems, posting records to databases, triggering workflows in other platforms, and synchronizing data between applications.",
            "headings": [{"level": "h1", "text": "API Task Integration"}, {"level": "h2", "text": "Configuration"}, {"level": "h2", "text": "Authentication Methods"}],
            "code_blocks": [],
            "word_count": 138
        },
        {
            "id": "aa_credential_vault_007",
            "title": "Credential Vault",
            "url": "https://docs.automationanywhere.com/bundle/enterprise-v2019/page/enterprise-cloud/topics/control-room/credential-vault.htm",
            "content": "The Credential Vault is a secure, centralized repository for storing and managing sensitive information such as usernames, passwords, API keys, and other credentials used by bots during automation. The Credential Vault uses AES-256 encryption to protect stored credentials and provides role-based access control to ensure that only authorized users and bots can access specific credentials. Key features include: creating credential entries with multiple attributes, assigning credentials to specific bots or roles, automatic credential rotation support, audit logging of credential access, integration with external key management systems, and support for CyberArk and HashiCorp Vault integration. To use credentials in a bot, you reference them through the Credential Vault action which securely retrieves the credential values at runtime. This eliminates the need to hardcode sensitive information in bot scripts. Best practices include regular credential rotation, using least-privilege access, and monitoring credential usage through audit logs.",
            "headings": [{"level": "h1", "text": "Credential Vault"}, {"level": "h2", "text": "Security Features"}, {"level": "h2", "text": "Best Practices"}],
            "code_blocks": [],
            "word_count": 152
        },
        {
            "id": "aa_workload_008",
            "title": "Workload Management",
            "url": "https://docs.automationanywhere.com/bundle/enterprise-v2019/page/enterprise-cloud/topics/control-room/workload-management.htm",
            "content": "Workload Management (WLM) in Automation Anywhere enables intelligent distribution and processing of work items across multiple bot runners. WLM uses queues to manage work items that need to be processed by bots. Key concepts include: Work Items are individual units of work (e.g., invoices to process, emails to respond to), Queues are containers that hold work items and manage their processing order, Device Pools are groups of bot runner machines that can process queue items, and Queue Owners manage queue configurations and monitor processing status. WLM supports automatic load balancing, priority-based processing, SLA management, and real-time monitoring of queue status. To implement WLM: create a queue in the Control Room, add work items to the queue (manually, via API, or from another bot), configure a device pool with available bot runners, and create a bot that processes work items from the queue. WLM provides analytics on processing throughput, error rates, and SLA compliance.",
            "headings": [{"level": "h1", "text": "Workload Management"}, {"level": "h2", "text": "Key Concepts"}, {"level": "h2", "text": "Implementation Steps"}],
            "code_blocks": [],
            "word_count": 157
        },
        {
            "id": "aa_iq_bot_009",
            "title": "IQ Bot - Intelligent Document Processing",
            "url": "https://docs.automationanywhere.com/bundle/enterprise-v2019/page/enterprise-cloud/topics/iq-bot/iq-bot-overview.htm",
            "content": "IQ Bot is Automation Anywhere's intelligent document processing (IDP) solution that uses artificial intelligence and machine learning to extract data from semi-structured and unstructured documents. IQ Bot can process invoices, purchase orders, receipts, contracts, and other business documents with high accuracy. The platform uses computer vision, natural language processing (NLP), and fuzzy logic to identify and extract fields from documents. Key features include: pre-trained extraction models for common document types, custom model training with as few as 5 sample documents, support for multiple document formats (PDF, scanned images, Word, Excel), multi-language support, human-in-the-loop validation for low-confidence extractions, and continuous learning from human corrections. IQ Bot integrates seamlessly with the RPA platform, allowing bots to automatically send documents for processing and receive extracted data for downstream automation. The platform provides accuracy metrics and analytics to monitor extraction performance.",
            "headings": [{"level": "h1", "text": "IQ Bot Overview"}, {"level": "h2", "text": "Features"}, {"level": "h2", "text": "Supported Documents"}],
            "code_blocks": [],
            "word_count": 152
        },
        {
            "id": "aa_bot_insight_010",
            "title": "Bot Insight Analytics",
            "url": "https://docs.automationanywhere.com/bundle/enterprise-v2019/page/enterprise-cloud/topics/bot-insight/bot-insight-overview.htm",
            "content": "Bot Insight is the native analytics and reporting platform within Automation Anywhere that provides real-time visibility into your automation program. Bot Insight offers two types of analytics: Operational Analytics tracks bot performance metrics including execution times, success/failure rates, error types, and resource utilization. Business Analytics tracks custom business metrics defined within bots such as processing volumes, cost savings, time saved, and ROI metrics. Key features include customizable dashboards with drag-and-drop widgets, pre-built dashboard templates, real-time and historical data visualization, automated report generation and scheduling, role-based dashboard access, and export capabilities for further analysis. Bot Insight supports various chart types including bar charts, line charts, pie charts, tables, and KPI widgets. To use Business Analytics, developers add 'Bot Insight' actions in their bots to log custom metrics. The platform aggregates this data and provides trend analysis, anomaly detection, and comparative reporting.",
            "headings": [{"level": "h1", "text": "Bot Insight Analytics"}, {"level": "h2", "text": "Operational Analytics"}, {"level": "h2", "text": "Business Analytics"}],
            "code_blocks": [],
            "word_count": 148
        },
        {
            "id": "aa_aari_011",
            "title": "AARI - Automation Anywhere Robotic Interface",
            "url": "https://docs.automationanywhere.com/bundle/enterprise-v2019/page/enterprise-cloud/topics/aari/aari-overview.htm",
            "content": "AARI (Automation Anywhere Robotic Interface) is a process orchestration solution that enables collaboration between humans and software bots. AARI provides a unified interface where business users can initiate, monitor, and interact with automated processes without technical expertise. Key features include: Process Templates for defining human-bot workflows, web-based and mobile interfaces for user interaction, task assignment and routing based on roles and skills, real-time process status tracking, form-based data collection from users, integration with Microsoft Teams and other collaboration tools, and process analytics. AARI supports both attended and unattended automation scenarios. In attended scenarios, bots assist users by performing repetitive tasks while users handle exceptions and decisions. The AARI platform includes pre-built process templates for common use cases like document processing, employee onboarding, IT service requests, and customer service workflows.",
            "headings": [{"level": "h1", "text": "AARI Overview"}, {"level": "h2", "text": "Human-Bot Collaboration"}, {"level": "h2", "text": "Use Cases"}],
            "code_blocks": [],
            "word_count": 140
        },
        {
            "id": "aa_deployment_012",
            "title": "Bot Deployment and Scheduling",
            "url": "https://docs.automationanywhere.com/bundle/enterprise-v2019/page/enterprise-cloud/topics/control-room/bot-deployment.htm",
            "content": "Deploying and scheduling bots in Automation Anywhere involves configuring when, where, and how bots execute. Deployment options include: Run Now for immediate execution, Schedule for time-based execution using cron-like scheduling, Trigger-based for event-driven execution (file arrival, email receipt, API call), and Queue-based for workload-managed execution. To deploy a bot: navigate to the bot in the Control Room, select 'Run' or 'Schedule', choose target Bot Runner devices, configure input parameters, and set execution options (high priority, run as specific user). Scheduling supports complex patterns including recurring schedules, specific dates/times, timezone handling, and dependency chains. Bot deployment monitoring provides real-time execution status, output variables, error details, and performance metrics. Best practices include: test in staging environments before production deployment, monitor initial executions closely, implement alerting for failed executions, use device pools for high-availability deployments, and maintain version control of bot configurations.",
            "headings": [{"level": "h1", "text": "Bot Deployment"}, {"level": "h2", "text": "Deployment Options"}, {"level": "h2", "text": "Scheduling"}],
            "code_blocks": [],
            "word_count": 153
        },
        {
            "id": "aa_packages_013",
            "title": "Actions and Packages",
            "url": "https://docs.automationanywhere.com/bundle/enterprise-v2019/page/enterprise-cloud/topics/bot-creator/actions-packages.htm",
            "content": "Automation Anywhere uses a package-based architecture where automation capabilities are organized into logical groups called packages. Each package contains related actions that perform specific functions. Core packages include: Excel Advanced for spreadsheet operations (open, read, write, format, create pivot tables), Browser for web automation (open, navigate, click, fill forms, extract data), Email for email operations (send, receive, parse, manage attachments), PDF for document processing (extract text, merge, split, fill forms), Database for database operations (connect, query, insert, update), File and Folder for file system operations (create, copy, move, delete, search), String for text manipulation (substring, replace, regex, format), REST Web Service for API integration, and many more. Custom packages can be created using the Package SDK for specialized automation needs. The platform supports package versioning and automatic updates through the Control Room. Each action within a package has configurable properties and supports variable inputs and outputs.",
            "headings": [{"level": "h1", "text": "Actions and Packages"}, {"level": "h2", "text": "Core Packages"}, {"level": "h2", "text": "Custom Packages"}],
            "code_blocks": [],
            "word_count": 155
        },
        {
            "id": "aa_security_014",
            "title": "Security and Compliance",
            "url": "https://docs.automationanywhere.com/bundle/enterprise-v2019/page/enterprise-cloud/topics/security/security-overview.htm",
            "content": "Automation Anywhere implements comprehensive security features to protect enterprise automation environments. Security capabilities include: Role-Based Access Control (RBAC) with granular permissions for users, bots, and resources. The platform supports integration with Active Directory, LDAP, and SAML 2.0 for single sign-on (SSO) authentication. Data encryption is applied at rest (AES-256) and in transit (TLS 1.2/1.3). The Credential Vault provides secure credential storage with encryption and access auditing. Audit logging captures all user and bot activities for compliance reporting. The platform is compliant with SOC 2 Type II, ISO 27001, GDPR, HIPAA, and PCI DSS. Additional security features include: multi-factor authentication (MFA), IP whitelisting, session timeout configuration, bot execution isolation, and secure communication between components. Security best practices include implementing least-privilege access, enabling MFA for all admin accounts, regular access reviews, monitoring audit logs for suspicious activities, and keeping the platform updated with security patches.",
            "headings": [{"level": "h1", "text": "Security and Compliance"}, {"level": "h2", "text": "Authentication"}, {"level": "h2", "text": "Data Protection"}],
            "code_blocks": [],
            "word_count": 156
        },
        {
            "id": "aa_cloud_migration_015",
            "title": "Cloud Migration Guide",
            "url": "https://docs.automationanywhere.com/bundle/enterprise-v2019/page/enterprise-cloud/topics/migration/cloud-migration.htm",
            "content": "Migrating to Automation Anywhere Cloud from on-premises involves several phases. Phase 1 - Assessment: Inventory existing bots, dependencies, and infrastructure requirements. Identify bots that need modification for cloud compatibility. Phase 2 - Planning: Create a migration timeline, identify migration order (start with simple bots), plan for credential migration, and establish testing procedures. Phase 3 - Environment Setup: Configure the cloud Control Room, set up user accounts and roles, configure device pools, and establish network connectivity. Phase 4 - Migration Execution: Use the Bot Migration Wizard to transfer bots from on-premises to cloud. The wizard handles package compatibility checks, variable mapping, and dependency resolution. Phase 5 - Testing: Execute migrated bots in a staging environment, validate outputs against on-premises results, and perform regression testing. Phase 6 - Cutover: Switch production workloads to the cloud environment, monitor closely during the initial period, and decommission on-premises infrastructure. Common challenges include network latency, credential re-configuration, package version differences, and custom dll dependencies.",
            "headings": [{"level": "h1", "text": "Cloud Migration Guide"}, {"level": "h2", "text": "Migration Phases"}, {"level": "h2", "text": "Common Challenges"}],
            "code_blocks": [],
            "word_count": 162
        },
        {
            "id": "aa_triggers_016",
            "title": "Bot Triggers and Events",
            "url": "https://docs.automationanywhere.com/bundle/enterprise-v2019/page/enterprise-cloud/topics/bot-creator/triggers.htm",
            "content": "Triggers in Automation Anywhere enable event-driven bot execution, allowing bots to respond automatically to specific conditions or events. Available trigger types include: File Trigger activates when files are created, modified, or deleted in monitored folders. Email Trigger activates when new emails arrive matching specific criteria (sender, subject, keywords). Folder Trigger monitors directory changes. Hot Key Trigger activates when users press specific keyboard shortcuts. Window Trigger activates when specified application windows open or close. Performance Trigger activates based on system performance metrics (CPU, memory usage). API Trigger allows external systems to start bots via REST API calls. To configure triggers: select the trigger type in Bot Creator, specify trigger conditions and filters, define the bot to execute when triggered, and set any input parameters. Triggers can be combined with conditions and schedules for complex automation scenarios. Best practices include using specific trigger conditions to avoid unnecessary executions, implementing debounce logic for rapid-fire events, and monitoring trigger execution logs.",
            "headings": [{"level": "h1", "text": "Bot Triggers and Events"}, {"level": "h2", "text": "Trigger Types"}, {"level": "h2", "text": "Configuration"}],
            "code_blocks": [],
            "word_count": 163
        },
        {
            "id": "aa_recorder_017",
            "title": "Universal Recorder",
            "url": "https://docs.automationanywhere.com/bundle/enterprise-v2019/page/enterprise-cloud/topics/bot-creator/recorder.htm",
            "content": "The Universal Recorder in Automation Anywhere captures user interactions with applications and automatically generates bot actions. It supports recording across web browsers, desktop applications, Citrix/VDI environments, and legacy systems. The recorder uses multiple capture technologies: Object Cloning captures UI elements using their properties (name, type, class, index), Image Recognition identifies elements using visual matching for applications where object properties are not accessible, and Coordinate-based capture uses screen coordinates as a fallback. During recording, the recorder captures mouse clicks, keyboard inputs, application navigation, data entry, and screen reading. After recording, actions can be edited, reordered, parameterized with variables, and enhanced with additional logic. The recorder supports Smart Recorder mode which uses AI to identify the most stable element selectors. Best practices include: recording in a consistent screen resolution, using object cloning over coordinates when possible, adding wait conditions for dynamic content, validating recordings across different environments, and refactoring recorded actions into modular sub-bots.",
            "headings": [{"level": "h1", "text": "Universal Recorder"}, {"level": "h2", "text": "Capture Technologies"}, {"level": "h2", "text": "Recording Best Practices"}],
            "code_blocks": [],
            "word_count": 160
        },
        {
            "id": "aa_community_edition_018",
            "title": "Community Edition Getting Started",
            "url": "https://docs.automationanywhere.com/bundle/enterprise-v2019/page/enterprise-cloud/topics/community-edition/getting-started.htm",
            "content": "Automation Anywhere Community Edition is a free, cloud-based RPA platform for developers, students, and small businesses to learn and build automations. To get started: Step 1 - Sign up at community.automationanywhere.com with your email address. Step 2 - After registration, you receive access to a cloud-based Control Room with pre-configured Bot Runner. Step 3 - Download and install the Bot Agent on your local machine to enable bot execution. Step 4 - Open the Control Room in your web browser, navigate to Automation, and create your first bot. Step 5 - Explore pre-built bot templates in the Bot Store for common automation scenarios. Community Edition includes most features of the enterprise platform with limitations on the number of bots and concurrent executions. It includes access to all core packages, the Bot Store for pre-built automations, community forums for support, and online training resources through Automation Anywhere University. The Community Edition is ideal for learning RPA concepts, building proof-of-concept automations, and preparing for Automation Anywhere certifications.",
            "headings": [{"level": "h1", "text": "Community Edition"}, {"level": "h2", "text": "Getting Started Steps"}, {"level": "h2", "text": "Features and Limitations"}],
            "code_blocks": [],
            "word_count": 165
        },
        {
            "id": "aa_excel_automation_019",
            "title": "Excel Automation",
            "url": "https://docs.automationanywhere.com/bundle/enterprise-v2019/page/enterprise-cloud/topics/bot-creator/excel-advanced.htm",
            "content": "The Excel Advanced package in Automation Anywhere provides comprehensive capabilities for automating Microsoft Excel operations. Key actions include: Open Workbook to open existing Excel files or create new ones, specifying whether to open in read-only mode. Get Cell operations read data from specific cells, ranges, or entire sheets. Set Cell operations write data to specific cells with formatting options. Create Table converts data ranges into Excel tables with headers. Pivot Table creates pivot tables from data ranges with configurable row/column/value fields. Find and Replace searches and replaces data across worksheets. Run Macro executes VBA macros within workbooks. Advanced features include: working with multiple worksheets, handling named ranges, conditional formatting, chart creation, data validation, and formula management. The package supports both .xls and .xlsx formats and can handle large files efficiently through streaming. Best practices include: closing workbooks after operations to release resources, using specific cell references rather than active cell, handling file locking for shared workbooks, and implementing error handling for file not found scenarios.",
            "headings": [{"level": "h1", "text": "Excel Automation"}, {"level": "h2", "text": "Key Actions"}, {"level": "h2", "text": "Advanced Features"}],
            "code_blocks": [],
            "word_count": 167
        },
        {
            "id": "aa_web_automation_020",
            "title": "Web Browser Automation",
            "url": "https://docs.automationanywhere.com/bundle/enterprise-v2019/page/enterprise-cloud/topics/bot-creator/browser-automation.htm",
            "content": "Automation Anywhere provides robust web browser automation capabilities through the Browser package. Supported browsers include Google Chrome, Microsoft Edge, and Internet Explorer. Key actions include: Open Browser to launch a URL in a specific browser, Navigate to navigate to URLs or use back/forward, Click to interact with web elements using CSS selectors, XPath, or element IDs, Set Value to enter text in input fields, Get Property to extract element attributes and text, Wait for Element to pause execution until elements appear, Execute JavaScript to run custom scripts in the browser context, and Extract Data to scrape structured data from web tables. The package supports handling multiple browser tabs and windows, iframe navigation, file download management, and popup handling. Advanced features include headless browser execution for background processing, proxy configuration, and cookie management. Best practices include: using stable selectors (IDs over XPath positions), implementing explicit waits for dynamic content, handling page load timeouts, using headless mode for server-side execution, and implementing retry logic for flaky web interactions.",
            "headings": [{"level": "h1", "text": "Web Browser Automation"}, {"level": "h2", "text": "Supported Browsers"}, {"level": "h2", "text": "Key Actions"}],
            "code_blocks": [],
            "word_count": 170
        }
    ]

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(DOCS_FILE, "w", encoding="utf-8") as f:
        json.dump(sample_docs, f, indent=2, ensure_ascii=False)
    logger.info(f"Created sample data with {len(sample_docs)} documents at {DOCS_FILE}")


if __name__ == "__main__":
    run_scraper()

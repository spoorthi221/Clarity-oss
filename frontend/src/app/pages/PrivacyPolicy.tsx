import { useNavigate } from "react-router";
import { ArrowLeft } from "lucide-react";
import { motion } from "motion/react";
import type { ReactNode } from "react";

export function PrivacyPolicy() {
  const navigate = useNavigate();

  return (
    <div className="min-h-screen" style={{ backgroundColor: '#FAF8F5' }}>
      {/* Header */}
      <nav className="sticky top-0 z-50 backdrop-blur-sm" style={{ backgroundColor: 'rgba(250,248,245,0.9)', borderBottom: '1px solid #E8E0D4' }}>
        <div className="max-w-3xl mx-auto flex items-center justify-between px-6 py-4">
          <button
            onClick={() => navigate(-1)}
            className="flex items-center gap-2 text-sm transition-colors"
            style={{ color: '#78716C' }}
            onMouseEnter={(e) => (e.currentTarget.style.color = '#1C1917')}
            onMouseLeave={(e) => (e.currentTarget.style.color = '#78716C')}
          >
            <ArrowLeft className="w-4 h-4" />
            Back
          </button>
          <div className="flex items-center gap-2.5">
            <span className="text-xl leading-none select-none" style={{ color: '#C8A96F' }}>&#10047;</span>
            <span className="text-lg font-semibold tracking-tight" style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}>
              Clarity
            </span>
          </div>
          <div className="w-16" />
        </div>
      </nav>

      {/* Content */}
      <motion.main
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="max-w-3xl mx-auto px-6 py-12 pb-24"
      >
        <div className="mb-10">
          <p className="text-sm font-medium tracking-wide uppercase mb-2" style={{ color: '#C8A96F' }}>Legal</p>
          <h1 className="text-3xl md:text-4xl font-bold mb-3" style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}>
            Privacy Policy
          </h1>
          <p className="text-sm" style={{ color: '#78716C' }}>
            Last updated: 25 March 2026 &nbsp;|&nbsp; Effective: 25 March 2026
          </p>
        </div>

        <div className="space-y-8">
          <Section title="1. Introduction">
            <p>
              Clarity ("we", "us", "our", or the "Platform") is operated by Clarity Technologies Private Limited, a company incorporated under the laws of India. This Privacy Policy describes how we collect, use, store, share, and protect your personal data when you use the Clarity application, website, APIs, and all related services (collectively, the "Services").
            </p>
            <p>
              By creating an account or using our Services, you acknowledge that you have read, understood, and agree to be bound by this Privacy Policy. If you do not agree, please do not use our Services.
            </p>
            <p>
              This policy is compliant with the <strong>Digital Personal Data Protection Act, 2023 (DPDP Act)</strong> of India, the <strong>Information Technology Act, 2000</strong>, and the <strong>Information Technology (Reasonable Security Practices and Procedures and Sensitive Personal Data or Information) Rules, 2011</strong>.
            </p>
          </Section>

          <Section title="2. Data We Collect">
            <p className="font-medium" style={{ color: '#1C1917' }}>2.1 Information You Provide Directly</p>
            <ul>
              <li><strong>Account Information:</strong> Full name, email address, mobile phone number (+91), password (hashed and salted — never stored in plaintext), and investor experience level.</li>
              <li><strong>Identity Verification:</strong> OTP codes sent via email/SMS for account creation and login. These are temporarily stored and automatically deleted after verification or expiry (10 minutes).</li>
              <li><strong>Financial Documents:</strong> ITR filings, Form 16, bank statements, salary slips, insurance policies, mutual fund statements, and other documents you upload to your Document Vault. We extract structured data from these documents using AI.</li>
              <li><strong>Portfolio Information:</strong> Investment holdings, watchlists, and portfolio data you manually enter or connect.</li>
              <li><strong>Chat Conversations:</strong> Messages you send to Clarity AI (our AI assistant), including text queries about markets, finance, and taxes. These conversations are stored to provide contextual assistance.</li>
              <li><strong>User Preferences:</strong> AI explanation style, notification preferences, language, display settings, and memory retention settings.</li>
            </ul>

            <p className="font-medium mt-4" style={{ color: '#1C1917' }}>2.2 Information Collected Automatically</p>
            <ul>
              <li><strong>Usage Data:</strong> Pages visited, features used, session duration, button clicks, and interaction patterns within the app.</li>
              <li><strong>Device Information:</strong> Browser type, operating system, screen resolution, and device identifiers.</li>
              <li><strong>Log Data:</strong> IP address, access timestamps, error logs, and API request metadata.</li>
            </ul>

            <p className="font-medium mt-4" style={{ color: '#1C1917' }}>2.3 Information From Third-Party Sources</p>
            <ul>
              <li><strong>Google Sign-In:</strong> If you sign in with Google, we receive your name, email address, and profile picture from Google. We do not access your Google contacts, drive, or other Google data.</li>
              <li><strong>Market Data:</strong> We fetch publicly available market data from NSE, BSE, and licensed data providers to power our market intelligence features. This is not personal data.</li>
            </ul>
          </Section>

          <Section title="3. How We Use Your Data">
            <p>We use your personal data strictly for the following purposes:</p>
            <ul>
              <li><strong>Service Delivery:</strong> To provide AI-powered financial analysis, document processing, market intelligence, tax planning, and personalised morning briefs.</li>
              <li><strong>AI Personalisation:</strong> To train your personal AI memory in Clarity AI so it understands your financial situation, preferences, and goals. <em>AI memory can be disabled at any time in Settings → Privacy.</em></li>
              <li><strong>Authentication & Security:</strong> To verify your identity via OTP, maintain session security, and prevent unauthorised access.</li>
              <li><strong>Communication:</strong> To send OTPs, daily morning briefs, market alerts, weekly digests, and account-related notifications — only through channels you have opted into.</li>
              <li><strong>Improvement:</strong> To debug errors, improve AI accuracy, and enhance the user experience. We may analyse aggregate, anonymised usage patterns. We do <strong>not</strong> use your personal financial data for any purpose other than serving you.</li>
            </ul>
            <div className="mt-4 p-4 rounded-xl" style={{ backgroundColor: '#FEF3C7', border: '1px solid #F59E0B' }}>
              <p className="text-sm font-semibold" style={{ color: '#92400E' }}>⚠️ What We Never Do</p>
              <ul className="mt-2 text-sm" style={{ color: '#92400E' }}>
                <li>We <strong>never sell</strong> your personal data or financial documents to any third party.</li>
                <li>We <strong>never share</strong> your data with advertisers, data brokers, or marketing companies.</li>
                <li>We <strong>never use</strong> your financial documents to train generalised AI models. Your data trains only <em>your</em> personal AI memory.</li>
                <li>We <strong>never provide</strong> investment advice or manage your money. Clarity is an intelligence tool, not a financial advisor.</li>
              </ul>
            </div>
          </Section>

          <Section title="4. Data Storage & Security">
            <p className="font-medium" style={{ color: '#1C1917' }}>4.1 Where Your Data Lives</p>
            <ul>
              <li><strong>Primary Database:</strong> Google Cloud Firestore — with data residency in Indian regions (asia-south1, Mumbai).</li>
              <li><strong>Vector Database:</strong> Pinecone — used to store document and conversation embeddings for AI search. Stores numerical vectors, not raw text.</li>
              <li><strong>Authentication:</strong> Firebase Authentication with encrypted token storage.</li>
              <li><strong>File Storage:</strong> Documents you upload are processed server-side. Extracted data is stored in Firestore. We do not retain raw document files after processing unless required for re-analysis features.</li>
            </ul>

            <p className="font-medium mt-4" style={{ color: '#1C1917' }}>4.2 Security Measures</p>
            <ul>
              <li>256-bit TLS/SSL encryption for all data in transit.</li>
              <li>AES-256 encryption for data at rest in our databases.</li>
              <li>Passwords hashed using industry-standard bcrypt with unique salts.</li>
              <li>JWT-based session management with configurable expiry.</li>
              <li>Firestore security rules enforcing row-level access — users can only read/write their own data.</li>
              <li>Rate limiting on all API endpoints to prevent abuse (free tier: 10 queries/day, 2/minute).</li>
              <li>No API keys or secrets exposed to the frontend; all sensitive operations happen server-side.</li>
            </ul>

            <p className="font-medium mt-4" style={{ color: '#1C1917' }}>4.3 Data Retention</p>
            <ul>
              <li><strong>Account Data:</strong> Retained while your account is active. Deleted within 30 days of account deletion request.</li>
              <li><strong>AI Memory:</strong> Retained per your selected retention period (30 days, 90 days, 1 year, or indefinitely). You can clear all AI memory instantly from Settings.</li>
              <li><strong>Chat History:</strong> Retained while your account is active. You can delete all chat history from Settings at any time.</li>
              <li><strong>OTP Codes:</strong> Automatically deleted after 10 minutes.</li>
              <li><strong>Server Logs:</strong> Retained for a maximum of 90 days, then automatically purged.</li>
            </ul>
          </Section>

          <Section title="5. Third-Party Services">
            <p>We use the following third-party services to operate the Platform. Each has been selected for its security posture and compliance standards:</p>
            <div className="overflow-x-auto mt-3">
              <table className="w-full text-sm" style={{ borderCollapse: 'collapse' }}>
                <thead>
                  <tr style={{ borderBottom: '2px solid #E8E0D4' }}>
                    <th className="text-left py-2 pr-4 font-semibold" style={{ color: '#1C1917' }}>Service</th>
                    <th className="text-left py-2 pr-4 font-semibold" style={{ color: '#1C1917' }}>Purpose</th>
                    <th className="text-left py-2 font-semibold" style={{ color: '#1C1917' }}>Data Shared</th>
                  </tr>
                </thead>
                <tbody style={{ color: '#78716C' }}>
                  <tr style={{ borderBottom: '1px solid #E8E0D4' }}>
                    <td className="py-2.5 pr-4">Google Firebase</td>
                    <td className="py-2.5 pr-4">Authentication, database</td>
                    <td className="py-2.5">Email, name, auth tokens</td>
                  </tr>
                  <tr style={{ borderBottom: '1px solid #E8E0D4' }}>
                    <td className="py-2.5 pr-4">Anthropic (Claude)</td>
                    <td className="py-2.5 pr-4">AI responses &amp; analysis</td>
                    <td className="py-2.5">Chat messages, document excerpts (for processing only; not used for model training per Anthropic's API terms)</td>
                  </tr>
                  <tr style={{ borderBottom: '1px solid #E8E0D4' }}>
                    <td className="py-2.5 pr-4">Pinecone</td>
                    <td className="py-2.5 pr-4">Vector search</td>
                    <td className="py-2.5">Numerical embeddings (not raw text)</td>
                  </tr>
                  <tr style={{ borderBottom: '1px solid #E8E0D4' }}>
                    <td className="py-2.5 pr-4">SendGrid / SMTP</td>
                    <td className="py-2.5 pr-4">Email delivery</td>
                    <td className="py-2.5">Email address, OTP codes</td>
                  </tr>
                  <tr style={{ borderBottom: '1px solid #E8E0D4' }}>
                    <td className="py-2.5 pr-4">MSG91</td>
                    <td className="py-2.5 pr-4">SMS OTP delivery</td>
                    <td className="py-2.5">Phone number, OTP codes</td>
                  </tr>
                  <tr>
                    <td className="py-2.5 pr-4">Tavily / SerpAPI</td>
                    <td className="py-2.5 pr-4">Web search for real-time data</td>
                    <td className="py-2.5">Search queries (no personal identifiers)</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p className="mt-3">
              We do not permit any third-party service provider to use your data for their own purposes. Data is shared only to the extent necessary to provide the specific service.
            </p>
          </Section>

          <Section title="6. Your Rights Under the DPDP Act, 2023">
            <p>As a data principal under Indian law, you have the following rights:</p>
            <ul>
              <li><strong>Right to Access:</strong> Request a summary of your personal data processed by us. Use the "Download my data" feature in Settings → Privacy.</li>
              <li><strong>Right to Correction:</strong> Update or correct your personal information through your Profile page.</li>
              <li><strong>Right to Erasure:</strong> Request deletion of your account and all associated data. We will process this within 30 days.</li>
              <li><strong>Right to Grievance Redressal:</strong> File complaints about data processing via our Grievance Officer (details below).</li>
              <li><strong>Right to Nominate:</strong> Nominate another individual to exercise your data rights in case of your death or incapacity.</li>
              <li><strong>Right to Withdraw Consent:</strong> Withdraw consent for any specific data processing activity at any time. Note that withdrawing consent for essential services may limit your ability to use those features.</li>
            </ul>
          </Section>

          <Section title="7. Cookies & Tracking">
            <p>
              Clarity uses only <strong>essential cookies</strong> required for authentication and session management. We do <strong>not</strong> use:
            </p>
            <ul>
              <li>Third-party advertising cookies</li>
              <li>Cross-site tracking pixels</li>
              <li>Browser fingerprinting</li>
              <li>Social media tracking widgets</li>
            </ul>
            <p>
              We may use anonymised, aggregate analytics to understand feature usage and improve the product. No individual-level tracking data is shared with any third party.
            </p>
          </Section>

          <Section title="8. Children's Privacy">
            <p>
              Clarity is not intended for individuals under the age of 18. We do not knowingly collect personal data from minors. If you are a parent or guardian and believe your child has provided us with personal data, please contact us immediately and we will delete such data within 72 hours.
            </p>
          </Section>

          <Section title="9. Data Breach Notification">
            <p>
              In the unlikely event of a data breach that may affect your personal data, we will:
            </p>
            <ul>
              <li>Notify the Data Protection Board of India within 72 hours as required by the DPDP Act.</li>
              <li>Notify affected users via email and in-app notification within 72 hours of becoming aware of the breach.</li>
              <li>Provide details of the nature of the breach, data affected, and remedial measures taken.</li>
            </ul>
          </Section>

          <Section title="10. Changes to This Policy">
            <p>
              We may update this Privacy Policy from time to time. When we make material changes, we will notify you via email or in-app notification at least 30 days before the changes take effect. Continued use of the Services after the effective date constitutes acceptance of the updated policy.
            </p>
          </Section>

          <Section title="11. Grievance Officer">
            <p>
              If you have any concerns about our data practices or wish to exercise your rights, please contact our Grievance Officer:
            </p>
            <div className="mt-3 p-4 rounded-xl" style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}>
              <p className="text-sm" style={{ color: '#1C1917' }}><strong>Grievance Officer</strong></p>
              <p className="text-sm mt-1" style={{ color: '#78716C' }}>Clarity Technologies Private Limited</p>
              <p className="text-sm" style={{ color: '#78716C' }}>Email: privacy@clarity.ai</p>
              <p className="text-sm" style={{ color: '#78716C' }}>Response time: Within 30 days of receiving your request</p>
            </div>
          </Section>

          <Section title="12. Governing Law">
            <p>
              This Privacy Policy is governed by the laws of the Republic of India. Any disputes arising under this policy shall be subject to the exclusive jurisdiction of the courts in Bengaluru, Karnataka, India.
            </p>
          </Section>
        </div>
      </motion.main>

      {/* Footer */}
      <footer className="px-6 py-8" style={{ borderTop: '1px solid #E8E0D4' }}>
        <div className="max-w-3xl mx-auto flex flex-col items-center gap-3">
          <p className="text-sm flex items-center gap-1.5" style={{ color: '#78716C' }}>
            Made in India <span className="text-base">&#127470;&#127475;</span>
          </p>
          <p className="text-[11px]" style={{ color: '#A8A29E' }}>
            &copy; 2026 Clarity Technologies Pvt. Ltd. All rights reserved.
          </p>
        </div>
      </footer>
    </div>
  );
}

/* ── Reusable section component ── */
function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <motion.section
      initial={{ opacity: 0, y: 12 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "-50px" }}
      transition={{ duration: 0.4 }}
      className="rounded-xl p-6 md:p-8"
      style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
    >
      <h2 className="text-lg font-bold mb-4" style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}>
        {title}
      </h2>
      <div
        className="space-y-3 text-sm leading-relaxed [&_ul]:list-disc [&_ul]:pl-5 [&_ul]:space-y-2 [&_strong]:text-[#1C1917]"
        style={{ color: '#78716C' }}
      >
        {children}
      </div>
    </motion.section>
  );
}

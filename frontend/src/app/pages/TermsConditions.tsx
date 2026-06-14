import { useNavigate } from "react-router";
import { ArrowLeft } from "lucide-react";
import { motion } from "motion/react";
import type { ReactNode } from "react";

export function TermsConditions() {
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
            Terms &amp; Conditions
          </h1>
          <p className="text-sm" style={{ color: '#78716C' }}>
            Last updated: 25 March 2026 &nbsp;|&nbsp; Effective: 25 March 2026
          </p>
        </div>

        <div className="space-y-8">
          <Section title="1. Acceptance of Terms">
            <p>
              These Terms and Conditions ("Terms") constitute a legally binding agreement between you ("User", "you", "your") and Clarity Technologies Private Limited ("Clarity", "we", "us", "our"), a company incorporated under the Companies Act, 2013, governing your use of the Clarity application, website, and all related services (the "Services").
            </p>
            <p>
              By creating an account, accessing, or using the Services, you agree to be bound by these Terms. If you do not agree, you must immediately cease using the Services.
            </p>
          </Section>

          <Section title="2. Eligibility">
            <ul>
              <li>You must be at least <strong>18 years of age</strong> to use the Services.</li>
              <li>You must be a resident of India or legally permitted to access financial information services from your jurisdiction.</li>
              <li>You must provide accurate, current, and complete information during registration and keep your account information up to date.</li>
              <li>You may only maintain <strong>one account</strong>. Creating multiple accounts may result in termination of all accounts.</li>
            </ul>
          </Section>

          <Section title="3. Nature of Services">
            <div className="p-4 rounded-xl" style={{ backgroundColor: '#FEF2F2', border: '1px solid #FCA5A5' }}>
              <p className="text-sm font-semibold" style={{ color: '#991B1B' }}>🚨 Critical Disclaimer</p>
              <p className="text-sm mt-2" style={{ color: '#991B1B' }}>
                Clarity is a <strong>financial information and intelligence platform</strong>. We are <strong>NOT</strong> a SEBI-registered investment advisor, portfolio manager, stock broker, or financial planner. Nothing on the Platform constitutes investment advice, tax advice, or a recommendation to buy, sell, or hold any financial instrument.
              </p>
            </div>
            <p className="mt-4">Clarity provides:</p>
            <ul>
              <li><strong>Market Intelligence:</strong> AI-powered analysis of publicly available market data from NSE, BSE, and other sources, presented in plain language.</li>
              <li><strong>Document Processing:</strong> Automated extraction and structuring of information from your uploaded financial documents (ITR, Form 16, bank statements, etc.).</li>
              <li><strong>AI Conversations:</strong> Chat-based interface powered by Clarity AI, our AI assistant, for financial queries, tax questions, and market explanations.</li>
              <li><strong>Morning Briefs:</strong> Personalised daily market summaries based on your preferences and portfolio.</li>
              <li><strong>Tax Intelligence:</strong> Informational tools to help you understand your tax situation. This is <strong>not</strong> a substitute for professional tax advice from a Chartered Accountant.</li>
            </ul>
          </Section>

          <Section title="4. Account Security">
            <ul>
              <li>You are solely responsible for maintaining the confidentiality of your account credentials.</li>
              <li>You must immediately notify us at <span style={{ color: '#C8A96F' }}>security@clarity.ai</span> if you suspect unauthorised access to your account.</li>
              <li>We are not liable for any loss or damage arising from unauthorised use of your account due to your failure to safeguard your credentials.</li>
              <li>We use OTP-based two-factor verification for account creation and may require additional verification for sensitive operations.</li>
              <li>We reserve the right to suspend or terminate accounts that exhibit suspicious activity, including but not limited to automated scraping, brute-force login attempts, or abuse of API endpoints.</li>
            </ul>
          </Section>

          <Section title="5. Acceptable Use">
            <p>You agree <strong>not to</strong>:</p>
            <ul>
              <li>Use the Services for any unlawful purpose or in violation of any applicable laws, including SEBI regulations, RBI guidelines, or the IT Act, 2000.</li>
              <li>Upload documents that are forged, fraudulent, or that you do not have the legal right to share.</li>
              <li>Attempt to reverse-engineer, decompile, or extract the source code, AI models, or algorithms of the Services.</li>
              <li>Use automated scripts, bots, or crawlers to access the Services or extract data in bulk.</li>
              <li>Redistribute, resell, or sublicense any data, reports, or content generated by the Services.</li>
              <li>Impersonate another person or misrepresent your affiliation with any entity.</li>
              <li>Attempt to circumvent rate limits, security controls, or access restrictions.</li>
              <li>Upload malicious files, viruses, or content designed to disrupt the Services.</li>
              <li>Use Clarity-generated analysis in any regulatory filing, prospectus, or offering document without independent professional verification.</li>
            </ul>
          </Section>

          <Section title="6. Subscription & Payments">
            <p className="font-medium" style={{ color: '#1C1917' }}>6.1 Free Tier</p>
            <ul>
              <li>New users receive access to a free tier with limited daily queries (currently 10 queries/day).</li>
              <li>Free tier features may change at our discretion with 30 days' notice.</li>
            </ul>

            <p className="font-medium mt-4" style={{ color: '#1C1917' }}>6.2 Paid Subscriptions</p>
            <ul>
              <li>Premium features require a paid subscription. Pricing and features will be displayed on the Platform before purchase.</li>
              <li>All prices are in Indian Rupees (₹) and inclusive of applicable GST.</li>
              <li>Subscriptions auto-renew unless cancelled at least 24 hours before the renewal date.</li>
            </ul>

            <p className="font-medium mt-4" style={{ color: '#1C1917' }}>6.3 Refunds</p>
            <ul>
              <li>Refund requests must be submitted within 7 days of payment.</li>
              <li>Refunds are processed within 5–10 business days to the original payment method.</li>
              <li>No refunds will be issued for partial billing periods or if the account has been terminated for violation of these Terms.</li>
            </ul>
          </Section>

          <Section title="7. Intellectual Property">
            <ul>
              <li><strong>Our IP:</strong> The Clarity name, logo, brand identity, software, AI models, algorithms, document processing pipelines, and all original content on the Platform are the exclusive intellectual property of Clarity Technologies Private Limited. All rights reserved.</li>
              <li><strong>Your Data:</strong> You retain full ownership of all personal data and documents you upload. By uploading, you grant us a limited, non-exclusive licence to process this data solely to provide the Services to you.</li>
              <li><strong>AI Outputs:</strong> Responses generated by Clarity AI are outputs of artificial intelligence and carry no warranty of accuracy. You may use these outputs for personal decision-making. Commercial redistribution of AI outputs is prohibited without written consent.</li>
              <li><strong>Open Source:</strong> Certain components of the Platform may use open-source libraries. Relevant licences and attributions are documented separately.</li>
            </ul>
          </Section>

          <Section title="8. Disclaimer of Warranties">
            <div className="p-4 rounded-xl" style={{ backgroundColor: '#FEF3C7', border: '1px solid #F59E0B' }}>
              <p className="text-sm" style={{ color: '#92400E' }}>
                THE SERVICES ARE PROVIDED "AS IS" AND "AS AVAILABLE" WITHOUT ANY WARRANTIES OF ANY KIND, WHETHER EXPRESS, IMPLIED, OR STATUTORY, INCLUDING BUT NOT LIMITED TO WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, OR NON-INFRINGEMENT.
              </p>
            </div>
            <ul className="mt-4">
              <li>We do not warrant that market data displayed is real-time, complete, or error-free. Data may be delayed or unavailable during market disruptions.</li>
              <li>AI-generated responses may contain inaccuracies, hallucinations, or outdated information. Always verify critical financial decisions with qualified professionals.</li>
              <li>Document processing is automated and may misinterpret or incorrectly extract information. You are responsible for verifying the accuracy of extracted data.</li>
              <li>We do not guarantee uninterrupted or error-free operation of the Services. Scheduled and emergency maintenance may cause temporary downtime.</li>
              <li>Past performance of any financial instrument discussed on the Platform does not guarantee future results.</li>
            </ul>
          </Section>

          <Section title="9. Limitation of Liability">
            <p>
              To the maximum extent permitted by applicable Indian law:
            </p>
            <ul>
              <li>Clarity shall not be liable for any <strong>indirect, incidental, special, consequential, or punitive damages</strong>, including but not limited to loss of profits, data, goodwill, or investment losses.</li>
              <li>Our total aggregate liability for any claims arising from or related to the Services shall not exceed the <strong>amount you paid to us in the 12 months preceding the claim</strong>, or ₹5,000, whichever is greater.</li>
              <li>We are not liable for decisions you make based on information provided by the Platform. All financial decisions are made at your own risk.</li>
              <li>We are not liable for any loss resulting from third-party service outages (e.g., NSE API downtime, Firebase outages, LLM provider issues).</li>
            </ul>
          </Section>

          <Section title="10. Indemnification">
            <p>
              You agree to indemnify, defend, and hold harmless Clarity Technologies Private Limited, its directors, officers, employees, and agents from and against any claims, damages, losses, liabilities, costs, and expenses (including legal fees) arising from:
            </p>
            <ul>
              <li>Your use of the Services.</li>
              <li>Your violation of these Terms.</li>
              <li>Your violation of any third-party rights.</li>
              <li>Any content or documents you upload that are fraudulent, misleading, or infringe on others' rights.</li>
            </ul>
          </Section>

          <Section title="11. Termination">
            <ul>
              <li><strong>By You:</strong> You may delete your account at any time from your Profile settings. Upon deletion, all your data will be permanently erased within 30 days.</li>
              <li><strong>By Us:</strong> We may suspend or terminate your account immediately if you violate these Terms, engage in fraudulent activity, or if required to do so by law or a court order.</li>
              <li><strong>Effect of Termination:</strong> Upon termination, your right to access the Services ceases immediately. Sections 7 (Intellectual Property), 8 (Disclaimer), 9 (Limitation of Liability), 10 (Indemnification), and 14 (Governing Law) survive termination.</li>
            </ul>
          </Section>

          <Section title="12. Modifications to Services & Terms">
            <ul>
              <li>We may modify, update, or discontinue any feature of the Services at any time.</li>
              <li>Material changes to these Terms will be communicated via email or in-app notification at least <strong>30 days</strong> before taking effect.</li>
              <li>Continued use after the effective date of modified Terms constitutes acceptance.</li>
              <li>If you disagree with modified Terms, your sole remedy is to stop using the Services and delete your account.</li>
            </ul>
          </Section>

          <Section title="13. Dispute Resolution">
            <ul>
              <li><strong>Informal Resolution:</strong> Before initiating formal proceedings, you agree to contact us at <span style={{ color: '#C8A96F' }}>legal@clarity.ai</span> and attempt to resolve the dispute informally for a period of 30 days.</li>
              <li><strong>Arbitration:</strong> If informal resolution fails, the dispute shall be referred to a sole arbitrator appointed under the Arbitration and Conciliation Act, 1996. The arbitration shall be conducted in English, seated in Bengaluru, Karnataka.</li>
              <li><strong>No Class Actions:</strong> You agree to resolve disputes with us on an individual basis. You waive any right to participate in class-action lawsuits or class-wide arbitration.</li>
            </ul>
          </Section>

          <Section title="14. Governing Law & Jurisdiction">
            <p>
              These Terms are governed by and construed in accordance with the laws of the Republic of India, without regard to conflict of law principles. The courts of Bengaluru, Karnataka, India shall have exclusive jurisdiction over any disputes arising from these Terms.
            </p>
          </Section>

          <Section title="15. Severability">
            <p>
              If any provision of these Terms is held to be invalid, illegal, or unenforceable by a court of competent jurisdiction, the remaining provisions shall remain in full force and effect. The invalid provision shall be modified to the minimum extent necessary to make it valid and enforceable.
            </p>
          </Section>

          <Section title="16. Entire Agreement">
            <p>
              These Terms, together with the Privacy Policy and any other policies referenced herein, constitute the entire agreement between you and Clarity regarding the Services. These Terms supersede all prior agreements, negotiations, and communications, whether written or oral.
            </p>
          </Section>

          <Section title="17. Contact Us">
            <div className="p-4 rounded-xl" style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}>
              <p className="text-sm" style={{ color: '#1C1917' }}><strong>Clarity Technologies Private Limited</strong></p>
              <p className="text-sm mt-2" style={{ color: '#78716C' }}>General enquiries: <span style={{ color: '#C8A96F' }}>hello@clarity.ai</span></p>
              <p className="text-sm" style={{ color: '#78716C' }}>Legal & compliance: <span style={{ color: '#C8A96F' }}>legal@clarity.ai</span></p>
              <p className="text-sm" style={{ color: '#78716C' }}>Security concerns: <span style={{ color: '#C8A96F' }}>security@clarity.ai</span></p>
              <p className="text-sm" style={{ color: '#78716C' }}>Privacy & data rights: <span style={{ color: '#C8A96F' }}>privacy@clarity.ai</span></p>
            </div>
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

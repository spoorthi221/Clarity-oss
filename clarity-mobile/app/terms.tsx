import { ReactNode } from "react";
import { router } from "expo-router";
import {
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  View,
} from "react-native";
import { ArrowLeft } from "lucide-react-native";

import { AppText } from "@/src/components/ui";
import { colors, radii, spacing } from "@/src/theme/tokens";
import { fontFamilies } from "@/src/theme/typography";

export default function TermsConditionsScreen() {
  const handleBack = () => {
    if (router.canGoBack()) {
      router.back();
    } else {
      router.replace("/");
    }
  };

  return (
    <View style={styles.container}>
      <View style={styles.header}>
        <Pressable onPress={handleBack} style={styles.backBtn} accessibilityRole="button" accessibilityLabel="Go back">
          <ArrowLeft size={16} color={colors.mutedForeground} />
          <AppText style={styles.backText}>Back</AppText>
        </Pressable>
        <View style={styles.brandGroup}>
          <AppText style={styles.brandGlyph}>✿</AppText>
          <AppText style={styles.brandName}>Clarity</AppText>
        </View>
        <View style={styles.headerSpacer} />
      </View>

      <ScrollView contentContainerStyle={styles.scrollContent}>
        <View style={styles.hero}>
          <AppText style={styles.kicker}>LEGAL</AppText>
          <AppText style={styles.title}>Terms &amp; Conditions</AppText>
          <AppText style={styles.metaLine}>Last updated: 25 March 2026  |  Effective: 25 March 2026</AppText>
        </View>

        <View style={styles.sectionsWrap}>
          <Section title="1. Acceptance of Terms">
            <Paragraph>
              These Terms and Conditions (&ldquo;Terms&rdquo;) constitute a legally binding agreement between you (&ldquo;User&rdquo;, &ldquo;you&rdquo;, &ldquo;your&rdquo;) and Clarity Technologies Private Limited (&ldquo;Clarity&rdquo;, &ldquo;we&rdquo;, &ldquo;us&rdquo;, &ldquo;our&rdquo;), a company incorporated under the Companies Act, 2013, governing your use of the Clarity application, website, and all related services (the &ldquo;Services&rdquo;).
            </Paragraph>
            <Paragraph>
              By creating an account, accessing, or using the Services, you agree to be bound by these Terms. If you do not agree, you must immediately cease using the Services.
            </Paragraph>
          </Section>

          <Section title="2. Eligibility">
            <Bullet>You must be at least <Strong>18 years of age</Strong> to use the Services.</Bullet>
            <Bullet>You must be a resident of India or legally permitted to access financial information services from your jurisdiction.</Bullet>
            <Bullet>You must provide accurate, current, and complete information during registration and keep your account information up to date.</Bullet>
            <Bullet>You may only maintain <Strong>one account</Strong>. Creating multiple accounts may result in termination of all accounts.</Bullet>
          </Section>

          <Section title="3. Nature of Services">
            <View style={[styles.callout, styles.calloutDanger]}>
              <AppText style={[styles.calloutTitle, { color: "#991B1B" }]}>🚨 Critical Disclaimer</AppText>
              <AppText style={[styles.calloutBody, { color: "#991B1B" }]}>
                Clarity is a <Strong>financial information and intelligence platform</Strong>. We are <Strong>NOT</Strong> a SEBI-registered investment advisor, portfolio manager, stock broker, or financial planner. Nothing on the Platform constitutes investment advice, tax advice, or a recommendation to buy, sell, or hold any financial instrument.
              </AppText>
            </View>
            <Paragraph>Clarity provides:</Paragraph>
            <Bullet><Strong>Market Intelligence:</Strong> AI-powered analysis of publicly available market data from NSE, BSE, and other sources, presented in plain language.</Bullet>
            <Bullet><Strong>Document Processing:</Strong> Automated extraction and structuring of information from your uploaded financial documents (ITR, Form 16, bank statements, etc.).</Bullet>
            <Bullet><Strong>AI Conversations:</Strong> Chat-based interface powered by Clarity AI, our AI assistant, for financial queries, tax questions, and market explanations.</Bullet>
            <Bullet><Strong>Morning Briefs:</Strong> Personalised daily market summaries based on your preferences and portfolio.</Bullet>
            <Bullet><Strong>Tax Intelligence:</Strong> Informational tools to help you understand your tax situation. This is <Strong>not</Strong> a substitute for professional tax advice from a Chartered Accountant.</Bullet>
          </Section>

          <Section title="4. Account Security">
            <Bullet>You are solely responsible for maintaining the confidentiality of your account credentials.</Bullet>
            <Bullet>You must immediately notify us at <MutedLink>security@clarity.ai</MutedLink> if you suspect unauthorised access to your account.</Bullet>
            <Bullet>We are not liable for any loss or damage arising from unauthorised use of your account due to your failure to safeguard your credentials.</Bullet>
            <Bullet>We use OTP-based two-factor verification for account creation and may require additional verification for sensitive operations.</Bullet>
            <Bullet>We reserve the right to suspend or terminate accounts that exhibit suspicious activity, including but not limited to automated scraping, brute-force login attempts, or abuse of API endpoints.</Bullet>
          </Section>

          <Section title="5. Acceptable Use">
            <Paragraph>You agree <Strong>not to</Strong>:</Paragraph>
            <Bullet>Use the Services for any unlawful purpose or in violation of any applicable laws, including SEBI regulations, RBI guidelines, or the IT Act, 2000.</Bullet>
            <Bullet>Upload documents that are forged, fraudulent, or that you do not have the legal right to share.</Bullet>
            <Bullet>Attempt to reverse-engineer, decompile, or extract the source code, AI models, or algorithms of the Services.</Bullet>
            <Bullet>Use automated scripts, bots, or crawlers to access the Services or extract data in bulk.</Bullet>
            <Bullet>Redistribute, resell, or sublicense any data, reports, or content generated by the Services.</Bullet>
            <Bullet>Impersonate another person or misrepresent your affiliation with any entity.</Bullet>
            <Bullet>Attempt to circumvent rate limits, security controls, or access restrictions.</Bullet>
            <Bullet>Upload malicious files, viruses, or content designed to disrupt the Services.</Bullet>
            <Bullet>Use Clarity-generated analysis in any regulatory filing, prospectus, or offering document without independent professional verification.</Bullet>
          </Section>

          <Section title="6. Subscription & Payments">
            <SubHeading>6.1 Free Tier</SubHeading>
            <Bullet>New users receive access to a free tier with limited daily queries (currently 10 queries/day).</Bullet>
            <Bullet>Free tier features may change at our discretion with 30 days&apos; notice.</Bullet>

            <SubHeading>6.2 Paid Subscriptions</SubHeading>
            <Bullet>Premium features require a paid subscription. Pricing and features will be displayed on the Platform before purchase.</Bullet>
            <Bullet>All prices are in Indian Rupees (₹) and inclusive of applicable GST.</Bullet>
            <Bullet>Subscriptions auto-renew unless cancelled at least 24 hours before the renewal date.</Bullet>

            <SubHeading>6.3 Refunds</SubHeading>
            <Bullet>Refund requests must be submitted within 7 days of payment.</Bullet>
            <Bullet>Refunds are processed within 5–10 business days to the original payment method.</Bullet>
            <Bullet>No refunds will be issued for partial billing periods or if the account has been terminated for violation of these Terms.</Bullet>
          </Section>

          <Section title="7. Intellectual Property">
            <Bullet><Strong>Our IP:</Strong> The Clarity name, logo, brand identity, software, AI models, algorithms, document processing pipelines, and all original content on the Platform are the exclusive intellectual property of Clarity Technologies Private Limited. All rights reserved.</Bullet>
            <Bullet><Strong>Your Data:</Strong> You retain full ownership of all personal data and documents you upload. By uploading, you grant us a limited, non-exclusive licence to process this data solely to provide the Services to you.</Bullet>
            <Bullet><Strong>AI Outputs:</Strong> Responses generated by Clarity AI are outputs of artificial intelligence and carry no warranty of accuracy. You may use these outputs for personal decision-making. Commercial redistribution of AI outputs is prohibited without written consent.</Bullet>
            <Bullet><Strong>Open Source:</Strong> Certain components of the Platform may use open-source libraries. Relevant licences and attributions are documented separately.</Bullet>
          </Section>

          <Section title="8. Disclaimer of Warranties">
            <View style={[styles.callout, styles.calloutWarning]}>
              <AppText style={[styles.calloutBody, { color: "#92400E" }]}>
                THE SERVICES ARE PROVIDED &ldquo;AS IS&rdquo; AND &ldquo;AS AVAILABLE&rdquo; WITHOUT ANY WARRANTIES OF ANY KIND, WHETHER EXPRESS, IMPLIED, OR STATUTORY, INCLUDING BUT NOT LIMITED TO WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, OR NON-INFRINGEMENT.
              </AppText>
            </View>
            <Bullet>We do not warrant that market data displayed is real-time, complete, or error-free. Data may be delayed or unavailable during market disruptions.</Bullet>
            <Bullet>AI-generated responses may contain inaccuracies, hallucinations, or outdated information. Always verify critical financial decisions with qualified professionals.</Bullet>
            <Bullet>Document processing is automated and may misinterpret or incorrectly extract information. You are responsible for verifying the accuracy of extracted data.</Bullet>
            <Bullet>We do not guarantee uninterrupted or error-free operation of the Services. Scheduled and emergency maintenance may cause temporary downtime.</Bullet>
            <Bullet>Past performance of any financial instrument discussed on the Platform does not guarantee future results.</Bullet>
          </Section>

          <Section title="9. Limitation of Liability">
            <Paragraph>To the maximum extent permitted by applicable Indian law:</Paragraph>
            <Bullet>Clarity shall not be liable for any <Strong>indirect, incidental, special, consequential, or punitive damages</Strong>, including but not limited to loss of profits, data, goodwill, or investment losses.</Bullet>
            <Bullet>Our total aggregate liability for any claims arising from or related to the Services shall not exceed the <Strong>amount you paid to us in the 12 months preceding the claim</Strong>, or ₹5,000, whichever is greater.</Bullet>
            <Bullet>We are not liable for decisions you make based on information provided by the Platform. All financial decisions are made at your own risk.</Bullet>
            <Bullet>We are not liable for any loss resulting from third-party service outages (e.g., NSE API downtime, Firebase outages, LLM provider issues).</Bullet>
          </Section>

          <Section title="10. Indemnification">
            <Paragraph>
              You agree to indemnify, defend, and hold harmless Clarity Technologies Private Limited, its directors, officers, employees, and agents from and against any claims, damages, losses, liabilities, costs, and expenses (including legal fees) arising from:
            </Paragraph>
            <Bullet>Your use of the Services.</Bullet>
            <Bullet>Your violation of these Terms.</Bullet>
            <Bullet>Your violation of any third-party rights.</Bullet>
            <Bullet>Any content or documents you upload that are fraudulent, misleading, or infringe on others&apos; rights.</Bullet>
          </Section>

          <Section title="11. Termination">
            <Bullet><Strong>By You:</Strong> You may delete your account at any time from your Profile settings. Upon deletion, all your data will be permanently erased within 30 days.</Bullet>
            <Bullet><Strong>By Us:</Strong> We may suspend or terminate your account immediately if you violate these Terms, engage in fraudulent activity, or if required to do so by law or a court order.</Bullet>
            <Bullet><Strong>Effect of Termination:</Strong> Upon termination, your right to access the Services ceases immediately. Sections 7 (Intellectual Property), 8 (Disclaimer), 9 (Limitation of Liability), 10 (Indemnification), and 14 (Governing Law) survive termination.</Bullet>
          </Section>

          <Section title="12. Modifications to Services & Terms">
            <Bullet>We may modify, update, or discontinue any feature of the Services at any time.</Bullet>
            <Bullet>Material changes to these Terms will be communicated via email or in-app notification at least <Strong>30 days</Strong> before taking effect.</Bullet>
            <Bullet>Continued use after the effective date of modified Terms constitutes acceptance.</Bullet>
            <Bullet>If you disagree with modified Terms, your sole remedy is to stop using the Services and delete your account.</Bullet>
          </Section>

          <Section title="13. Dispute Resolution">
            <Bullet><Strong>Informal Resolution:</Strong> Before initiating formal proceedings, you agree to contact us at <MutedLink>legal@clarity.ai</MutedLink> and attempt to resolve the dispute informally for a period of 30 days.</Bullet>
            <Bullet><Strong>Arbitration:</Strong> If informal resolution fails, the dispute shall be referred to a sole arbitrator appointed under the Arbitration and Conciliation Act, 1996. The arbitration shall be conducted in English, seated in Bengaluru, Karnataka.</Bullet>
            <Bullet><Strong>No Class Actions:</Strong> You agree to resolve disputes with us on an individual basis. You waive any right to participate in class-action lawsuits or class-wide arbitration.</Bullet>
          </Section>

          <Section title="14. Governing Law & Jurisdiction">
            <Paragraph>
              These Terms are governed by and construed in accordance with the laws of the Republic of India, without regard to conflict of law principles. The courts of Bengaluru, Karnataka, India shall have exclusive jurisdiction over any disputes arising from these Terms.
            </Paragraph>
          </Section>

          <Section title="15. Severability">
            <Paragraph>
              If any provision of these Terms is held to be invalid, illegal, or unenforceable by a court of competent jurisdiction, the remaining provisions shall remain in full force and effect. The invalid provision shall be modified to the minimum extent necessary to make it valid and enforceable.
            </Paragraph>
          </Section>

          <Section title="16. Entire Agreement">
            <Paragraph>
              These Terms, together with the Privacy Policy and any other policies referenced herein, constitute the entire agreement between you and Clarity regarding the Services. These Terms supersede all prior agreements, negotiations, and communications, whether written or oral.
            </Paragraph>
          </Section>

          <Section title="17. Contact Us">
            <View style={styles.contactCard}>
              <AppText style={styles.contactTitle}>Clarity Technologies Private Limited</AppText>
              <AppText style={styles.contactLine}>General enquiries: <MutedLink>hello@clarity.ai</MutedLink></AppText>
              <AppText style={styles.contactLine}>Legal &amp; compliance: <MutedLink>legal@clarity.ai</MutedLink></AppText>
              <AppText style={styles.contactLine}>Security concerns: <MutedLink>security@clarity.ai</MutedLink></AppText>
              <AppText style={styles.contactLine}>Privacy &amp; data rights: <MutedLink>privacy@clarity.ai</MutedLink></AppText>
            </View>
          </Section>
        </View>

        <View style={styles.footer}>
          <AppText style={styles.footerLine}>Made in India 🇮🇳</AppText>
          <AppText style={styles.footerFinePrint}>© 2026 Clarity Technologies Pvt. Ltd. All rights reserved.</AppText>
        </View>
      </ScrollView>
    </View>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <View style={styles.sectionCard}>
      <AppText style={styles.sectionTitle}>{title}</AppText>
      <View style={styles.sectionBody}>{children}</View>
    </View>
  );
}

function Paragraph({ children }: { children: ReactNode }) {
  return <AppText style={styles.paragraph}>{children}</AppText>;
}

function SubHeading({ children }: { children: ReactNode }) {
  return <AppText style={styles.subHeading}>{children}</AppText>;
}

function Bullet({ children }: { children: ReactNode }) {
  return (
    <View style={styles.bulletRow}>
      <AppText style={styles.bulletGlyph}>•</AppText>
      <AppText style={styles.bulletText}>{children}</AppText>
    </View>
  );
}

function Strong({ children }: { children: ReactNode }) {
  return <AppText style={styles.strong}>{children}</AppText>;
}

function MutedLink({ children }: { children: ReactNode }) {
  return <AppText style={styles.emailLink}>{children}</AppText>;
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: colors.background,
  },
  header: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: spacing.xl,
    paddingTop: Platform.OS === "ios" ? 52 : 32,
    paddingBottom: spacing.md,
    borderBottomWidth: 1,
    borderBottomColor: colors.border,
    backgroundColor: "rgba(250,248,245,0.9)",
  },
  backBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    minWidth: 72,
  },
  backText: {
    fontSize: 14,
    color: colors.mutedForeground,
  },
  brandGroup: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  brandGlyph: {
    fontSize: 20,
    color: colors.primary,
  },
  brandName: {
    fontFamily: fontFamilies.displaySemi,
    fontSize: 18,
    color: colors.foreground,
  },
  headerSpacer: {
    width: 72,
  },
  scrollContent: {
    paddingHorizontal: spacing.xl,
    paddingTop: spacing.x2l,
    paddingBottom: spacing.x2l + spacing.xl,
  },
  hero: {
    marginBottom: spacing.x2l,
  },
  kicker: {
    fontSize: 12,
    fontFamily: fontFamilies.sansMedium,
    letterSpacing: 1.2,
    color: colors.primary,
    marginBottom: spacing.xs,
  },
  title: {
    fontFamily: fontFamilies.displayBold,
    fontSize: 30,
    color: colors.foreground,
    marginBottom: spacing.sm,
  },
  metaLine: {
    fontSize: 12,
    color: colors.mutedForeground,
  },
  sectionsWrap: {
    gap: spacing.lg,
  },
  sectionCard: {
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radii.xl,
    padding: spacing.xl,
  },
  sectionTitle: {
    fontFamily: fontFamilies.displayBold,
    fontSize: 18,
    color: colors.foreground,
    marginBottom: spacing.md,
  },
  sectionBody: {
    gap: spacing.sm,
  },
  paragraph: {
    fontSize: 14,
    lineHeight: 21,
    color: colors.mutedForeground,
  },
  subHeading: {
    marginTop: spacing.md,
    fontSize: 14,
    fontFamily: fontFamilies.sansSemi,
    color: colors.foreground,
  },
  bulletRow: {
    flexDirection: "row",
    gap: spacing.sm,
    paddingLeft: spacing.sm,
  },
  bulletGlyph: {
    fontSize: 14,
    lineHeight: 21,
    color: colors.mutedForeground,
  },
  bulletText: {
    flex: 1,
    fontSize: 14,
    lineHeight: 21,
    color: colors.mutedForeground,
  },
  strong: {
    fontFamily: fontFamilies.sansSemi,
    color: colors.foreground,
  },
  emailLink: {
    color: colors.primary,
  },
  callout: {
    padding: spacing.lg,
    borderRadius: radii.lg,
    borderWidth: 1,
    gap: spacing.sm,
  },
  calloutDanger: {
    backgroundColor: "#FEF2F2",
    borderColor: "#FCA5A5",
  },
  calloutWarning: {
    backgroundColor: "#FEF3C7",
    borderColor: "#F59E0B",
  },
  calloutTitle: {
    fontSize: 14,
    fontFamily: fontFamilies.sansSemi,
  },
  calloutBody: {
    fontSize: 13,
    lineHeight: 20,
  },
  contactCard: {
    marginTop: spacing.sm,
    padding: spacing.lg,
    borderRadius: radii.lg,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    gap: 4,
  },
  contactTitle: {
    fontSize: 14,
    fontFamily: fontFamilies.sansSemi,
    color: colors.foreground,
    marginBottom: 4,
  },
  contactLine: {
    fontSize: 13,
    lineHeight: 19,
    color: colors.mutedForeground,
  },
  footer: {
    marginTop: spacing.x2l,
    paddingTop: spacing.xl,
    borderTopWidth: 1,
    borderTopColor: colors.border,
    alignItems: "center",
    gap: 6,
  },
  footerLine: {
    fontSize: 14,
    color: colors.mutedForeground,
  },
  footerFinePrint: {
    fontSize: 11,
    color: colors.mutedSoft,
  },
});

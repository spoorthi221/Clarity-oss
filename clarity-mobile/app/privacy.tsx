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

type ThirdPartyRow = { service: string; purpose: string; data: string };

const THIRD_PARTY_SERVICES: ThirdPartyRow[] = [
  { service: "Google Firebase", purpose: "Authentication, database", data: "Email, name, auth tokens" },
  { service: "DeepSeek (primary AI)", purpose: "AI responses & analysis (chat, document parsing, reasoning)", data: "Chat messages, document text excerpts (sent to DeepSeek API for processing the immediate request; not used for model training per DeepSeek's API terms)" },
  { service: "Anthropic (Claude)", purpose: "Vision OCR fallback — used only when scanned images/PDFs need OCR", data: "Image/PDF binary blocks (rare path; only fires when DeepSeek can't read the file)" },
  { service: "Pinecone", purpose: "Vector search", data: "Numerical embeddings (not raw text)" },
  { service: "SendGrid / SMTP", purpose: "Email delivery", data: "Email address, OTP codes" },
  { service: "MSG91", purpose: "SMS OTP delivery", data: "Phone number, OTP codes" },
  { service: "Tavily / SerpAPI", purpose: "Web search for real-time data", data: "Search queries (no personal identifiers)" },
];

export default function PrivacyPolicyScreen() {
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
          <AppText style={styles.title}>Privacy Policy</AppText>
          <AppText style={styles.metaLine}>Last updated: 25 March 2026  |  Effective: 25 March 2026</AppText>
        </View>

        <View style={styles.sectionsWrap}>
          <Section title="1. Introduction">
            <Paragraph>
              Clarity (&ldquo;we&rdquo;, &ldquo;us&rdquo;, &ldquo;our&rdquo;, or the &ldquo;Platform&rdquo;) is operated by Clarity Technologies Private Limited, a company incorporated under the laws of India. This Privacy Policy describes how we collect, use, store, share, and protect your personal data when you use the Clarity application, website, APIs, and all related services (collectively, the &ldquo;Services&rdquo;).
            </Paragraph>
            <Paragraph>
              By creating an account or using our Services, you acknowledge that you have read, understood, and agree to be bound by this Privacy Policy. If you do not agree, please do not use our Services.
            </Paragraph>
            <Paragraph>
              This policy is compliant with the <Strong>Digital Personal Data Protection Act, 2023 (DPDP Act)</Strong> of India, the <Strong>Information Technology Act, 2000</Strong>, and the <Strong>Information Technology (Reasonable Security Practices and Procedures and Sensitive Personal Data or Information) Rules, 2011</Strong>.
            </Paragraph>
          </Section>

          <Section title="2. Data We Collect">
            <SubHeading>2.1 Information You Provide Directly</SubHeading>
            <Bullet><Strong>Account Information:</Strong> Full name, email address, mobile phone number (+91), password (hashed and salted — never stored in plaintext), and investor experience level.</Bullet>
            <Bullet><Strong>Identity Verification:</Strong> OTP codes sent via email/SMS for account creation and login. These are temporarily stored and automatically deleted after verification or expiry (10 minutes).</Bullet>
            <Bullet><Strong>Financial Documents:</Strong> ITR filings, Form 16, bank statements, salary slips, insurance policies, mutual fund statements, and other documents you upload to your Document Vault. We extract structured data from these documents using AI.</Bullet>
            <Bullet><Strong>Portfolio Information:</Strong> Investment holdings, watchlists, and portfolio data you manually enter or connect.</Bullet>
            <Bullet><Strong>Chat Conversations:</Strong> Messages you send to Clarity AI (our AI assistant), including text queries about markets, finance, and taxes. These conversations are stored to provide contextual assistance.</Bullet>
            <Bullet><Strong>User Preferences:</Strong> AI explanation style, notification preferences, language, display settings, and memory retention settings.</Bullet>

            <SubHeading>2.2 Information Collected Automatically</SubHeading>
            <Bullet><Strong>Usage Data:</Strong> Pages visited, features used, session duration, button clicks, and interaction patterns within the app.</Bullet>
            <Bullet><Strong>Device Information:</Strong> Browser type, operating system, screen resolution, and device identifiers.</Bullet>
            <Bullet><Strong>Log Data:</Strong> IP address, access timestamps, error logs, and API request metadata.</Bullet>

            <SubHeading>2.3 Information From Third-Party Sources</SubHeading>
            <Bullet><Strong>Google Sign-In:</Strong> If you sign in with Google, we receive your name, email address, and profile picture from Google. We do not access your Google contacts, drive, or other Google data.</Bullet>
            <Bullet><Strong>Market Data:</Strong> We fetch publicly available market data from NSE, BSE, and licensed data providers to power our market intelligence features. This is not personal data.</Bullet>
          </Section>

          <Section title="3. How We Use Your Data">
            <Paragraph>We use your personal data strictly for the following purposes:</Paragraph>
            <Bullet><Strong>Service Delivery:</Strong> To provide AI-powered financial analysis, document processing, market intelligence, tax planning, and personalised morning briefs.</Bullet>
            <Bullet><Strong>AI Personalisation:</Strong> To train your personal AI memory in Clarity AI so it understands your financial situation, preferences, and goals. <Emphasis>AI memory can be disabled at any time in Settings → Privacy.</Emphasis></Bullet>
            <Bullet><Strong>Authentication &amp; Security:</Strong> To verify your identity via OTP, maintain session security, and prevent unauthorised access.</Bullet>
            <Bullet><Strong>Communication:</Strong> To send OTPs, daily morning briefs, market alerts, weekly digests, and account-related notifications — only through channels you have opted into.</Bullet>
            <Bullet><Strong>Improvement:</Strong> To debug errors, improve AI accuracy, and enhance the user experience. We may analyse aggregate, anonymised usage patterns. We do <Strong>not</Strong> use your personal financial data for any purpose other than serving you.</Bullet>

            <View style={styles.callout}>
              <AppText style={styles.calloutTitle}>⚠️ What We Never Do</AppText>
              <View style={styles.calloutList}>
                <CalloutBullet>We <Strong>never sell</Strong> your personal data or financial documents to any third party.</CalloutBullet>
                <CalloutBullet>We <Strong>never share</Strong> your data with advertisers, data brokers, or marketing companies.</CalloutBullet>
                <CalloutBullet>We <Strong>never use</Strong> your financial documents to train generalised AI models. Your data trains only <Emphasis>your</Emphasis> personal AI memory.</CalloutBullet>
                <CalloutBullet>We <Strong>never provide</Strong> investment advice or manage your money. Clarity is an intelligence tool, not a financial advisor.</CalloutBullet>
              </View>
            </View>
          </Section>

          <Section title="4. Data Storage & Security">
            <SubHeading>4.1 Where Your Data Lives</SubHeading>
            <Bullet><Strong>Primary Database:</Strong> Google Cloud Firestore — with data residency in Indian regions (asia-south1, Mumbai).</Bullet>
            <Bullet><Strong>Vector Database:</Strong> Pinecone — used to store document and conversation embeddings for AI search. Stores numerical vectors, not raw text.</Bullet>
            <Bullet><Strong>Authentication:</Strong> Firebase Authentication with encrypted token storage.</Bullet>
            <Bullet><Strong>File Storage:</Strong> Documents you upload are processed server-side. Extracted data is stored in Firestore. We do not retain raw document files after processing unless required for re-analysis features.</Bullet>

            <SubHeading>4.2 Security Measures</SubHeading>
            <Bullet>256-bit TLS/SSL encryption for all data in transit.</Bullet>
            <Bullet>AES-256 encryption for data at rest in our databases.</Bullet>
            <Bullet>Passwords hashed using industry-standard bcrypt with unique salts.</Bullet>
            <Bullet>JWT-based session management with configurable expiry.</Bullet>
            <Bullet>Firestore security rules enforcing row-level access — users can only read/write their own data.</Bullet>
            <Bullet>Rate limiting on all API endpoints to prevent abuse (free tier: 10 queries/day, 2/minute).</Bullet>
            <Bullet>No API keys or secrets exposed to the frontend; all sensitive operations happen server-side.</Bullet>

            <SubHeading>4.3 Data Retention</SubHeading>
            <Bullet><Strong>Account Data:</Strong> Retained while your account is active. Deleted within 30 days of account deletion request.</Bullet>
            <Bullet><Strong>AI Memory:</Strong> Retained per your selected retention period (30 days, 90 days, 1 year, or indefinitely). You can clear all AI memory instantly from Settings.</Bullet>
            <Bullet><Strong>Chat History:</Strong> Retained while your account is active. You can delete all chat history from Settings at any time.</Bullet>
            <Bullet><Strong>OTP Codes:</Strong> Automatically deleted after 10 minutes.</Bullet>
            <Bullet><Strong>Server Logs:</Strong> Retained for a maximum of 90 days, then automatically purged.</Bullet>
          </Section>

          <Section title="5. Third-Party Services">
            <Paragraph>We use the following third-party services to operate the Platform. Each has been selected for its security posture and compliance standards:</Paragraph>
            <View style={styles.thirdPartyList}>
              {THIRD_PARTY_SERVICES.map((row) => (
                <View key={row.service} style={styles.thirdPartyCard}>
                  <AppText style={styles.thirdPartyService}>{row.service}</AppText>
                  <View style={styles.thirdPartyRow}>
                    <AppText style={styles.thirdPartyLabel}>Purpose</AppText>
                    <AppText style={styles.thirdPartyValue}>{row.purpose}</AppText>
                  </View>
                  <View style={styles.thirdPartyRow}>
                    <AppText style={styles.thirdPartyLabel}>Data shared</AppText>
                    <AppText style={styles.thirdPartyValue}>{row.data}</AppText>
                  </View>
                </View>
              ))}
            </View>
            <Paragraph>
              We do not permit any third-party service provider to use your data for their own purposes. Data is shared only to the extent necessary to provide the specific service.
            </Paragraph>
          </Section>

          <Section title="6. Your Rights Under the DPDP Act, 2023">
            <Paragraph>As a data principal under Indian law, you have the following rights:</Paragraph>
            <Bullet><Strong>Right to Access:</Strong> Request a summary of your personal data processed by us. Use the &ldquo;Download my data&rdquo; feature in Settings → Privacy.</Bullet>
            <Bullet><Strong>Right to Correction:</Strong> Update or correct your personal information through your Profile page.</Bullet>
            <Bullet><Strong>Right to Erasure:</Strong> Request deletion of your account and all associated data. We will process this within 30 days.</Bullet>
            <Bullet><Strong>Right to Grievance Redressal:</Strong> File complaints about data processing via our Grievance Officer (details below).</Bullet>
            <Bullet><Strong>Right to Nominate:</Strong> Nominate another individual to exercise your data rights in case of your death or incapacity.</Bullet>
            <Bullet><Strong>Right to Withdraw Consent:</Strong> Withdraw consent for any specific data processing activity at any time. Note that withdrawing consent for essential services may limit your ability to use those features.</Bullet>
          </Section>

          <Section title="7. Cookies & Tracking">
            <Paragraph>
              Clarity uses only <Strong>essential cookies</Strong> required for authentication and session management. We do <Strong>not</Strong> use:
            </Paragraph>
            <Bullet>Third-party advertising cookies</Bullet>
            <Bullet>Cross-site tracking pixels</Bullet>
            <Bullet>Browser fingerprinting</Bullet>
            <Bullet>Social media tracking widgets</Bullet>
            <Paragraph>
              We may use anonymised, aggregate analytics to understand feature usage and improve the product. No individual-level tracking data is shared with any third party.
            </Paragraph>
          </Section>

          <Section title="8. Children's Privacy">
            <Paragraph>
              Clarity is not intended for individuals under the age of 18. We do not knowingly collect personal data from minors. If you are a parent or guardian and believe your child has provided us with personal data, please contact us immediately and we will delete such data within 72 hours.
            </Paragraph>
          </Section>

          <Section title="9. Data Breach Notification">
            <Paragraph>In the unlikely event of a data breach that may affect your personal data, we will:</Paragraph>
            <Bullet>Notify the Data Protection Board of India within 72 hours as required by the DPDP Act.</Bullet>
            <Bullet>Notify affected users via email and in-app notification within 72 hours of becoming aware of the breach.</Bullet>
            <Bullet>Provide details of the nature of the breach, data affected, and remedial measures taken.</Bullet>
          </Section>

          <Section title="10. Changes to This Policy">
            <Paragraph>
              We may update this Privacy Policy from time to time. When we make material changes, we will notify you via email or in-app notification at least 30 days before the changes take effect. Continued use of the Services after the effective date constitutes acceptance of the updated policy.
            </Paragraph>
          </Section>

          <Section title="11. Grievance Officer">
            <Paragraph>
              If you have any concerns about our data practices or wish to exercise your rights, please contact our Grievance Officer:
            </Paragraph>
            <View style={styles.officerCard}>
              <AppText style={styles.officerTitle}>Grievance Officer</AppText>
              <AppText style={styles.officerLine}>Clarity Technologies Private Limited</AppText>
              <AppText style={styles.officerLine}>Email: privacy@clarity.ai</AppText>
              <AppText style={styles.officerLine}>Response time: Within 30 days of receiving your request</AppText>
            </View>
          </Section>

          <Section title="12. Governing Law">
            <Paragraph>
              This Privacy Policy is governed by the laws of the Republic of India. Any disputes arising under this policy shall be subject to the exclusive jurisdiction of the courts in Bengaluru, Karnataka, India.
            </Paragraph>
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

function CalloutBullet({ children }: { children: ReactNode }) {
  return (
    <View style={styles.bulletRow}>
      <AppText style={[styles.bulletGlyph, { color: colors.warning }]}>•</AppText>
      <AppText style={[styles.bulletText, { color: colors.warning }]}>{children}</AppText>
    </View>
  );
}

function Strong({ children }: { children: ReactNode }) {
  return <AppText style={styles.strong}>{children}</AppText>;
}

function Emphasis({ children }: { children: ReactNode }) {
  return <AppText style={styles.emphasis}>{children}</AppText>;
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
  emphasis: {
    fontStyle: "italic",
  },
  callout: {
    marginTop: spacing.md,
    padding: spacing.lg,
    borderRadius: radii.lg,
    backgroundColor: "#FEF3C7",
    borderWidth: 1,
    borderColor: "#F59E0B",
    gap: spacing.sm,
  },
  calloutTitle: {
    fontSize: 14,
    fontFamily: fontFamilies.sansSemi,
    color: "#92400E",
  },
  calloutList: {
    gap: spacing.sm,
  },
  thirdPartyList: {
    gap: spacing.sm,
    marginTop: spacing.sm,
  },
  thirdPartyCard: {
    backgroundColor: colors.surface1,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radii.lg,
    padding: spacing.md,
    gap: 6,
  },
  thirdPartyService: {
    fontSize: 14,
    fontFamily: fontFamilies.sansSemi,
    color: colors.foreground,
  },
  thirdPartyRow: {
    flexDirection: "row",
    gap: spacing.sm,
  },
  thirdPartyLabel: {
    width: 92,
    fontSize: 12,
    fontFamily: fontFamilies.sansMedium,
    color: colors.mutedSoft,
  },
  thirdPartyValue: {
    flex: 1,
    fontSize: 13,
    lineHeight: 19,
    color: colors.mutedForeground,
  },
  officerCard: {
    marginTop: spacing.sm,
    padding: spacing.lg,
    borderRadius: radii.lg,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    gap: 4,
  },
  officerTitle: {
    fontSize: 14,
    fontFamily: fontFamilies.sansSemi,
    color: colors.foreground,
    marginBottom: 4,
  },
  officerLine: {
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

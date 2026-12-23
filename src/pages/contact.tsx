import type { GetStaticProps } from "next";
import Link from "next/link";
import Layout from "../components/Layout";
import legal from "../data/legal.json";
import { EMAIL, meetUrl, bookCall, preloadBooking } from "../lib/track";

// This repo is public, so the phone number and address live in env vars
// (.env.local here, project settings on Vercel) and show only when set.
interface Props { phone: string | null; address: string | null }

const Contact = ({ phone, address }: Props) => (
  <Layout
    title="Contact | Narun Yadav"
    description="Email, phone and business details for narun.in and the tools on its subdomains, plus how complaints are handled."
    path="/contact"
    noindex
  >
    <section className="page-hero">
      <div className="container">
        <nav className="crumbs" aria-label="Breadcrumb"><Link href="/">Home</Link> / <span>Contact</span></nav>
        <h1 className="page-hero__title">Contact</h1>
        <p className="page-hero__answer">
          Want to work together? <a href={meetUrl("contact")} target="_blank" rel="noopener noreferrer" onClick={(e) => bookCall(e, "contact")} onMouseEnter={preloadBooking}>Book a free 30-min call</a>.
          For help with a tool, a payment or a refund, email <a href={`mailto:${EMAIL}`}>{EMAIL}</a>. It comes straight to me.
        </p>
      </div>
    </section>
    <section className="page-section legal">
      <div className="container">
        <div className="legal__section">
          <h2 className="page-section__title">Business details</h2>
          <ul className="page-list">
            <li><strong>Business name:</strong> {legal.business}</li>
            <li><strong>Email:</strong> <a href={`mailto:${EMAIL}`}>{EMAIL}</a></li>
            {phone && <li><strong>Phone:</strong> <a href={`tel:${phone.replace(/[^+\d]/g, "")}`}>{phone}</a></li>}
            {address && <li><strong>Address:</strong> {address}</li>}
          </ul>
        </div>
        <div className="legal__section">
          <h2 className="page-section__title">Complaints</h2>
          <p className="page-section__p">
            I handle complaints myself. Grievance officer: Narun Yadav, proprietor, <a href={`mailto:${EMAIL}`}>{EMAIL}</a>.
            Tell me which tool it&apos;s about, your payment ID if you paid, and what happened. I confirm I got it within
            48 hours and sort it out within one month.
          </p>
        </div>
        <div className="legal__section">
          <h2 className="page-section__title">The fine print</h2>
          <ul className="page-list">
            {legal.policies.map((d) => <li key={d.slug}><Link href={`/${d.slug}`}>{d.h1}</Link></li>)}
          </ul>
        </div>
      </div>
    </section>
  </Layout>
);

export const getStaticProps: GetStaticProps<Props> = async () => ({
  props: {
    phone: process.env.BUSINESS_PHONE || null,
    address: process.env.BUSINESS_ADDRESS || null,
  },
});
export default Contact;

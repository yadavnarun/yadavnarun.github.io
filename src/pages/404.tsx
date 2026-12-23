import Link from "next/link";
import Layout from "../components/Layout";

const NotFound = () => (
  <Layout title="Page not found | Narun Yadav" description="This page doesn't exist." path="/404" noindex>
    <section className="page-hero">
      <div className="container">
        <h1 className="page-hero__title">404: nothing here</h1>
        <p className="page-hero__answer">
          Try the <Link href="/">home page</Link>, <Link href="/services">services</Link> or <Link href="/work">case studies</Link>.
        </p>
      </div>
    </section>
  </Layout>
);
export default NotFound;

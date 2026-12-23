import type { GetStaticPaths, GetStaticProps } from "next";
import OfferPage from "../../components/OfferPage";
import data, { offerBySlug } from "../../lib/seo";

const Page = ({ slug }: { slug: string }) => <OfferPage offer={offerBySlug(slug)!} section="Industries" />;

export const getStaticPaths: GetStaticPaths = async () => ({
  paths: data.industries.map((s) => ({ params: { slug: s.slug } })),
  fallback: false,
});
export const getStaticProps: GetStaticProps = async ({ params }) => ({ props: { slug: params!.slug } });
export default Page;

import AnimateIn from "../components/AnimateIn";
import data from "../data/site.json";
import { track } from "../lib/track";

export const faqs = data.faqs;

const FAQ = () => (
  <section className="faq" id="faq">
    <div className="container">
      <AnimateIn className="faq__header">
        <h2 className="faq__title">Questions</h2>
      </AnimateIn>
      <div className="faq__list">
        {faqs.map((f) => (
          <details
            key={f.q}
            className="faq__item"
            onToggle={(e) => {
              if ((e.target as HTMLDetailsElement).open) track("faq_open", { question: f.q });
            }}
          >
            <summary className="faq__q">{f.q}</summary>
            <p className="faq__a">{f.a}</p>
          </details>
        ))}
      </div>
    </div>
  </section>
);

export default FAQ;

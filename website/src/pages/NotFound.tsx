import { Title } from '../parts/bits.tsx';

export const NotFound = () => (
  <>
    <Title about="It may have moved, or the address has a mistake in it.">There is no page here</Title>
    <section className="band"><div className="wide"><p className="start"><a className="button" href="/">Go to the first page</a><a className="button line" href="/docs">Read the docs</a></p></div></section>
  </>
);

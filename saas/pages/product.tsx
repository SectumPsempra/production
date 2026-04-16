import dynamic from 'next/dynamic';

const ProductPage = dynamic(() => import('../components/ProductPage'), {
  ssr: false,
  loading: () => (
    <main className="min-h-screen flex items-center justify-center bg-gradient-to-br from-gray-50 to-gray-100 dark:from-gray-900 dark:to-gray-800">
      <p className="text-gray-500 dark:text-gray-400">Loading…</p>
    </main>
  ),
});

export default function Product() {
  return <ProductPage />;
}

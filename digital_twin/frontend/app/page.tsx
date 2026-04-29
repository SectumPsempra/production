import Twin from '@/components/twin';

export default function Home() {
  return (
    <main className="min-h-screen bg-gradient-to-br from-slate-50 to-gray-100">
      <div className="container mx-auto px-4 py-8">
        <div className="max-w-4xl mx-auto">
          <h1 className="text-4xl font-bold text-center text-gray-800 mb-2">
            Hey, I am Amit!! Talk to my twin to know more about me.
          </h1>
          <p className="text-center text-gray-600 mb-8">
            Follow me at https://www.linkedin.com/in/amit-bhatt/ for professional requests, collaboration or just say hi.
            I also write technical blogs on medium.com and dev.to where I am known as @baremetal-dev.
          </p>

          <div className="h-[600px]">
            <Twin />
          </div>

          <footer className="mt-8 text-center text-sm text-gray-500">
            <p>My Digital Twin in the cloud deployed on GCP</p>
          </footer>
        </div>
      </div>
    </main>
  );
}

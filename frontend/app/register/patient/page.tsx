import { PatientRegisterForm } from "@/components/auth/patient-register-form";
import { Footer } from "@/components/layout/footer";
import { Navbar } from "@/components/layout/navbar";

export default function PatientRegisterPage() {
  return (
    <div className="flex min-h-screen flex-col bg-gradient-to-b from-sky-50/60 via-white to-white">
      <Navbar />
      <main className="flex flex-1 items-center justify-center px-4 py-12 sm:px-6 lg:px-8">
        <PatientRegisterForm />
      </main>
      <Footer />
    </div>
  );
}

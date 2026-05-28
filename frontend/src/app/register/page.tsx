'use client';

import RegisterForm from '@/components/auth/RegisterForm';

export default function RegisterPage() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-100 px-4 py-10">
      <div className="w-full max-w-md">
        <div className="mb-8 text-center">
          <h1 className="text-4xl font-black tracking-tight text-blue-600">
            L-ENERGY
          </h1>
          <p className="mt-2 font-medium text-slate-500">
            공급망 탄소 거버넌스 플랫폼
          </p>
        </div>
        <RegisterForm />
      </div>
    </div>
  );
}

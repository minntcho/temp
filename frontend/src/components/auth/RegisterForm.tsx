'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { ArrowLeft, UserPlus } from 'lucide-react';
import apiClient from '@/lib/api';
import { useAuth } from '@/components/auth/AuthProvider';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';

const tierOptions = [
  { value: '0', label: 'Tier 0 - 원청사' },
  { value: '1', label: 'Tier 1 - 1차 협력사' },
  { value: '2', label: 'Tier 2 - 2차 협력사' },
];

export default function RegisterForm() {
  const { login } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [companyName, setCompanyName] = useState('');
  const [tierLevel, setTierLevel] = useState('1');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage('');
    setIsSubmitting(true);

    try {
      await apiClient.post('/api/auth/register', {
        email,
        password,
        company_name: companyName,
        tier_level: Number(tierLevel),
      });

      const formData = new FormData();
      formData.append('username', email);
      formData.append('password', password);

      const response = await apiClient.post('/api/auth/login', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });

      login(response.data.access_token);
    } catch (error: any) {
      const detail = error?.response?.data?.detail;
      if (detail === 'Email already registered') {
        setErrorMessage('이미 등록된 이메일입니다.');
      } else {
        setErrorMessage('회원가입에 실패했습니다. 입력값을 확인해 주세요.');
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Card className="w-full shadow-subtle">
      <CardHeader className="space-y-2">
        <Button asChild variant="ghost" size="sm" className="mb-2 w-fit px-2">
          <Link href="/login">
            <ArrowLeft className="h-4 w-4" />
            로그인
          </Link>
        </Button>
        <CardTitle className="text-center text-2xl">회원가입</CardTitle>
        <CardDescription className="text-center">
          공급망 PCF 관리를 위한 회사 계정을 생성합니다.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <label htmlFor="register-email" className="text-sm font-medium">
              이메일
            </label>
            <Input
              id="register-email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="user@company.com"
              autoComplete="email"
              required
            />
          </div>

          <div className="space-y-2">
            <label htmlFor="register-password" className="text-sm font-medium">
              비밀번호
            </label>
            <Input
              id="register-password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="8자 이상 입력"
              autoComplete="new-password"
              minLength={8}
              required
            />
          </div>

          <div className="space-y-2">
            <label htmlFor="company-name" className="text-sm font-medium">
              회사명
            </label>
            <Input
              id="company-name"
              value={companyName}
              onChange={(e) => setCompanyName(e.target.value)}
              placeholder="회사명을 입력하세요"
              autoComplete="organization"
              required
            />
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium">공급망 단계</label>
            <Select value={tierLevel} onValueChange={setTierLevel}>
              <SelectTrigger>
                <SelectValue placeholder="공급망 단계를 선택하세요" />
              </SelectTrigger>
              <SelectContent>
                {tierOptions.map((option) => (
                  <SelectItem key={option.value} value={option.value}>
                    {option.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          {errorMessage && (
            <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
              {errorMessage}
            </p>
          )}

          <Button type="submit" className="w-full" disabled={isSubmitting}>
            <UserPlus className="h-4 w-4" />
            {isSubmitting ? '가입 처리 중...' : '회원가입'}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

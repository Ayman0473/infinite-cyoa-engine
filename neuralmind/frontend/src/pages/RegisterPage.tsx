import { useState, type FormEvent } from "react";
import { Network } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { ApiError, authApi } from "@/lib/api";
import { useAuthStore } from "@/store/authStore";

export function RegisterPage() {
  const navigate = useNavigate();
  const setSession = useAuthStore((s) => s.setSession);

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const result = await authApi.register({
        email,
        password,
        full_name: fullName || undefined,
      });
      setSession(result.user, result.access_token, result.refresh_token);
      navigate("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to create account");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="research-grid-bg flex min-h-screen items-center justify-center bg-background p-4">
      <Card className="w-full max-w-md border-border-strong">
        <CardHeader className="space-y-2 text-center">
          <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-xl border border-accent/40 bg-accent/15 text-indigo-300">
            <Network className="h-5 w-5" />
          </div>
          <CardTitle className="text-lg">Create your NeuralMind workspace</CardTitle>
          <CardDescription>
            Every account receives an isolated knowledge graph and document index.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            {error && (
              <div className="rounded-lg border border-accent-rose/30 bg-accent-rose/10 px-3 py-2 text-xs text-rose-300">
                {error}
              </div>
            )}
            <div className="space-y-1.5">
              <label htmlFor="fullName" className="text-xs font-medium text-muted">
                Name
              </label>
              <Input
                id="fullName"
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Ada Lovelace"
              />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="email" className="text-xs font-medium text-muted">
                Email
              </label>
              <Input
                id="email"
                type="email"
                required
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="researcher@example.com"
              />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="password" className="text-xs font-medium text-muted">
                Password (min. 8 characters)
              </label>
              <Input
                id="password"
                type="password"
                required
                minLength={8}
                autoComplete="new-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
              />
            </div>
            <Button type="submit" className="w-full" disabled={loading}>
              {loading ? "Creating workspace..." : "Create Account"}
            </Button>
          </form>
          <p className="mt-4 text-center text-xs text-muted">
            Already registered?{" "}
            <Link to="/login" className="text-indigo-300 hover:underline">
              Sign in
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}

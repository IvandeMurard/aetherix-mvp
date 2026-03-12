"use client";

import { useState, useEffect } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import * as z from "zod";
import Link from "next/link";
import { ArrowLeft, CheckCircle2, Circle } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Form,
  FormControl,
  FormDescription,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import {
  integrationsConnectPmsPost,
  integrationsGetPmsConnectionGet,
  integrationsTriggerPmsSyncPost,
} from "@/app/openapi-client";

const pmsSchema = z.object({
  pmsProvider: z.string().min(1, "Provider is required"),
  pmsClientId: z.string().min(1, "Client ID is required"),
  pmsClientSecret: z.string().min(1, "Client Secret is required"),
});

export default function IntegrationsPage() {
  const [loading, setLoading] = useState(true);
  const [isConnected, setIsConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [syncResult, setSyncResult] = useState<{ propertiesSynced: number; reservationsSynced: number } | null>(null);

  const form = useForm<z.infer<typeof pmsSchema>>({
    resolver: zodResolver(pmsSchema),
    defaultValues: {
      pmsProvider: "apaleo",
      pmsClientId: "",
      pmsClientSecret: "",
    },
  });

  useEffect(() => {
    async function checkConnection() {
      try {
        const response = await integrationsGetPmsConnectionGet();
        if (response.data?.isConnected) {
          setIsConnected(true);
          form.reset({
            pmsProvider: response.data.pmsProvider,
            pmsClientId: response.data.pmsClientId,
            pmsClientSecret: "••••••••••••••••",
          });
        }
      } catch (err) {
        // 404 is fine, means not connected yet
      } finally {
        setLoading(false);
      }
    }
    checkConnection();
  }, [form]);

  async function onSubmit(values: z.infer<typeof pmsSchema>) {
    setError(null);
    try {
      const response = await integrationsConnectPmsPost({
        body: {
          pmsProvider: values.pmsProvider,
          pmsClientId: values.pmsClientId,
          pmsClientSecret: values.pmsClientSecret,
        },
      });

      if (response.data?.isConnected) {
        setIsConnected(true);
      }
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Authentication with Apaleo failed. Please check your credentials.");
    }
  }

  async function handleSync() {
    setSyncing(true);
    setSyncResult(null);
    try {
      const response = await integrationsTriggerPmsSyncPost();
      if (response.data) {
        setSyncResult({
          propertiesSynced: response.data.propertiesSynced,
          reservationsSynced: response.data.reservationsSynced,
        });
      }
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Sync failed. Please try again.");
    } finally {
      setSyncing(false);
    }
  }

  if (loading) {
    return (
      <div className="flex h-screen items-center justify-center">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary"></div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-zinc-950 p-8">
      <div className="max-w-2xl mx-auto space-y-8">
        <Link href="/dashboard" className="flex items-center text-sm text-muted-foreground hover:text-primary transition-colors">
          <ArrowLeft className="mr-2 h-4 w-4" />
          Back to Dashboard
        </Link>
        
        <div>
          <h1 className="text-3xl font-bold tracking-tight">PMS Integrations</h1>
          <p className="text-muted-foreground">Connect your Property Management System to begin Aetherix operations.</p>
        </div>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div>
                <CardTitle>Apaleo Sandbox</CardTitle>
                <CardDescription>
                  Connect your forever-free developer account from apaleo.dev
                </CardDescription>
              </div>
              {isConnected ? (
                <div className="flex items-center text-green-600 text-sm font-medium bg-green-50 px-3 py-1 rounded-full border border-green-100">
                  <CheckCircle2 className="mr-2 h-4 w-4" />
                  Connected
                </div>
              ) : (
                <div className="flex items-center text-zinc-400 text-sm font-medium bg-zinc-100 px-3 py-1 rounded-full border border-zinc-200">
                  <Circle className="mr-2 h-4 w-4 text-zinc-300" />
                  Disconnected
                </div>
              )}
            </div>
          </CardHeader>
          <CardContent>
            <Form {...form}>
              <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-6">
                <FormField
                  control={form.control}
                  name="pmsClientId"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>Client ID</FormLabel>
                      <FormControl>
                        <Input placeholder="aetherix-app-..." {...field} disabled={isConnected} />
                      </FormControl>
                      <FormDescription>
                        Found in your Apaleo Developer Portal under Apps.
                      </FormDescription>
                      <FormMessage />
                    </FormItem>
                  )}
                />
                
                <FormField
                  control={form.control}
                  name="pmsClientSecret"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>Client Secret</FormLabel>
                      <FormControl>
                        <Input type="password" placeholder="••••••••" {...field} disabled={isConnected} />
                      </FormControl>
                      <FormMessage />
                    </FormItem>
                  )}
                />

                {error && (
                  <div className="p-3 bg-destructive/10 border border-destructive/20 rounded-md text-sm text-destructive font-medium">
                    {error}
                  </div>
                )}

                {!isConnected && (
                  <Button type="submit" className="w-full" disabled={form.formState.isSubmitting}>
                    {form.formState.isSubmitting ? "Validating Connection..." : "Validate & Connect Apaleo"}
                  </Button>
                )}
                
                {isConnected && (
                  <Button variant="outline" className="w-full" onClick={() => setIsConnected(false)}>
                    Disconnect & Reset Credentials
                  </Button>
                )}
              </form>
            </Form>

            {isConnected && (
              <div className="mt-8 pt-8 border-t border-zinc-100 space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">Historical Ingestion</h3>
                  <Button 
                    onClick={handleSync} 
                    disabled={syncing}
                    variant={syncResult ? "outline" : "default"}
                  >
                    {syncing ? "Ingesting Data..." : syncResult ? "Re-sync Data" : "Begin Historical Sync"}
                  </Button>
                </div>
                
                <p className="text-sm text-muted-foreground">
                  Ingest last 90 days of properties and reservations to establish your baseline.
                </p>

                {syncResult && (
                  <div className="p-4 bg-zinc-900 text-zinc-100 rounded-lg space-y-2 animate-in fade-in slide-in-from-top-4">
                    <div className="flex justify-between text-xs font-mono uppercase text-zinc-500">
                      <span>Property Sync</span>
                      <span className="text-zinc-300">Success</span>
                    </div>
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <div className="text-2xl font-bold">{syncResult.propertiesSynced}</div>
                        <div className="text-[10px] uppercase tracking-tighter text-zinc-500">Properties Map</div>
                      </div>
                      <div>
                        <div className="text-2xl font-bold">{syncResult.reservationsSynced}</div>
                        <div className="text-[10px] uppercase tracking-tighter text-zinc-500">Reservations Ingested</div>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

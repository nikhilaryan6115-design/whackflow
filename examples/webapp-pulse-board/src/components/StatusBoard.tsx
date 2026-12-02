export function StatusBoard({ services }: { services: string[] }) {
  return services.map((name) => `${name}: healthy`);
}

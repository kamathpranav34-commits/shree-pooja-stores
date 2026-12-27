-- Run this in Supabase SQL Editor.
create extension if not exists pgcrypto;

create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text,
  phone text,
  role text not null default 'customer' check (role in ('customer','shopkeeper')),
  created_at timestamptz not null default now()
);

create table if not exists public.products (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  category text not null,
  description text not null default '',
  price numeric(10,2) not null check (price >= 0),
  stock integer not null default 0 check (stock >= 0),
  image_url text,
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.orders (
  id uuid primary key default gen_random_uuid(),
  customer_id uuid references auth.users(id),
  customer_name text not null,
  phone text not null,
  fulfilment text not null check (fulfilment in ('delivery','pickup')),
  delivery_address text,
  status text not null default 'pending_payment'
    check (status in ('pending_payment','confirmed','processing','out_for_delivery','ready_for_pickup','collected','delivered','cancelled')),
  payment_status text not null default 'pending'
    check (payment_status in ('pending','paid','failed','refunded')),
  total_amount numeric(10,2) not null check (total_amount >= 0),
  pickup_pin_hash text,
  pickup_pin_expires_at timestamptz,
  collected_at timestamptz,
  created_at timestamptz not null default now()
);

create table if not exists public.order_items (
  id uuid primary key default gen_random_uuid(),
  order_id uuid not null references public.orders(id) on delete cascade,
  product_id uuid not null references public.products(id),
  quantity integer not null check (quantity > 0),
  unit_price numeric(10,2) not null check (unit_price >= 0)
);

alter table public.profiles enable row level security;
alter table public.products enable row level security;
alter table public.orders enable row level security;
alter table public.order_items enable row level security;

-- Public can read active products. Writes must go through trusted backend/admin.
create policy "Anyone can view active products" on public.products
for select using (is_active = true);

-- Users can read/update only their own profile.
create policy "Users read own profile" on public.profiles
for select using (auth.uid() = id);
create policy "Users update own profile" on public.profiles
for update using (auth.uid() = id) with check (auth.uid() = id);

-- Customers can read only their orders and order items.
create policy "Customers read own orders" on public.orders
for select using (auth.uid() = customer_id);
create policy "Customers read own order items" on public.order_items
for select using (
  exists (select 1 from public.orders o where o.id = order_id and o.customer_id = auth.uid())
);

-- IMPORTANT:
-- Add shopkeeper policies only after creating the shopkeeper account and role-management
-- mechanism. Never let users self-assign role='shopkeeper'. Backend writes should use
-- service-role credentials stored only on the server, with strict authorization checks.
-- Consider replacing direct PIN table columns with a dedicated private table/RPC.

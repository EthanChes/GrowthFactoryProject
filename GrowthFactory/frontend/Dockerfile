# Stage 1: build the static assets.
FROM node:20-alpine AS build
WORKDIR /app

# Baked in at build time (Vite inlines VITE_* vars). VITE_API_BASE is left empty
# so the app calls /api on the same origin — nginx proxies it to the backend.
ARG VITE_USER_EMAIL=user@example.com
ARG VITE_API_BASE=
ENV VITE_USER_EMAIL=$VITE_USER_EMAIL VITE_API_BASE=$VITE_API_BASE

COPY package*.json ./
RUN npm install
COPY . .
RUN npm run build

# Stage 2: serve the build with nginx, proxying /api to the backend.
FROM nginx:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80

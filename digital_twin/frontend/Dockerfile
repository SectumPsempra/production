FROM nginx:alpine

# Copy the pre-built Next.js static export into nginx's web root
COPY out/ /usr/share/nginx/html/

# Custom nginx config for SPA routing and Cloud Run's port 8080
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 8080

CMD ["nginx", "-g", "daemon off;"]

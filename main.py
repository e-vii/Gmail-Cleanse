"""
Gmail Cleanse - Enhanced version
Delete promotions, spam, and adjust timeframe.
"""
import os
import pickle
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from googleapiclient.discovery import build
from google_auth_oauthlib.flow import InstalledAppFlow

class GmailCleaner:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Gmail Cleanse")
        self.root.geometry("550x450")
        
        self.service = None
        self.days_back = 30  # Default: 30 days
        self.setup_ui()
        self.check_auth()
    
    def setup_ui(self):
        # Main frame
        main_frame = ttk.Frame(self.root, padding="20")
        main_frame.grid(row=0, column=0, sticky="nsew")
        
        # Title
        ttk.Label(main_frame, text="Gmail Cleanse", 
                 font=("Arial", 16, "bold")).grid(row=0, column=0, pady=10)
        
        # Status
        self.status_label = ttk.Label(main_frame, text="Status: Not authenticated")
        self.status_label.grid(row=1, column=0, pady=5)
        
        # Days selector
        days_frame = ttk.Frame(main_frame)
        days_frame.grid(row=2, column=0, pady=5)
        
        ttk.Label(days_frame, text="Delete emails older than:").pack(side=tk.LEFT)
        
        self.days_var = tk.StringVar(value="30")
        days_spin = tk.Spinbox(days_frame, from_=1, to=365, 
                             textvariable=self.days_var, width=5)
        days_spin.pack(side=tk.LEFT, padx=5)
        ttk.Label(days_frame, text="days").pack(side=tk.LEFT)
        
        # Auth button
        self.auth_btn = ttk.Button(main_frame, text="Authenticate", 
                                  command=self.authenticate, width=20)
        self.auth_btn.grid(row=3, column=0, pady=10)
        
        # Stats
        self.stats_text = tk.Text(main_frame, height=5, width=50, state='disabled')
        self.stats_text.grid(row=4, column=0, pady=10)
        
        # Buttons - ADDED SPAM BUTTON
        btn_frame = ttk.Frame(main_frame)
        btn_frame.grid(row=5, column=0, pady=10)
        
        # Row 1
        row1 = ttk.Frame(btn_frame)
        row1.pack()
        
        ttk.Button(row1, text="🗑️ Delete Promotions", 
                  command=self.delete_promotions).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(row1, text="🚮 Delete Spam", 
                  command=self.delete_spam).pack(side=tk.LEFT, padx=5)
        
        # Row 2
        row2 = ttk.Frame(btn_frame)
        row2.pack(pady=5)
        
        ttk.Button(row2, text="🎯 Inbox Zero", 
                  command=self.inbox_zero).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(row2, text="📊 Refresh Stats", 
                  command=self.update_stats).pack(side=tk.LEFT, padx=5)
        
        # Log
        log_frame = ttk.LabelFrame(main_frame, text="Log", padding="10")
        log_frame.grid(row=6, column=0, pady=10, sticky="nsew")
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=8, width=50)
        self.log_text.pack()
    
    def log(self, msg):
        self.log_text.insert(tk.END, f"{msg}\n")
        self.log_text.see(tk.END)
        self.root.update()
    
    def check_auth(self):
        if os.path.exists('token.pickle'):
            try:
                with open('token.pickle', 'rb') as token:
                    creds = pickle.load(token)
                if creds and creds.valid:
                    self.service = build('gmail', 'v1', credentials=creds)
                    self.status_label.config(text="Status: Authenticated")
                    self.auth_btn.config(text="✅ Authenticated")
                    self.update_stats()
            except:
                pass

    def authenticate(self):
        # CHANGED: Added full Gmail scope
        SCOPES = ['https://mail.google.com/']  # Full access
        creds = None
        
        # Find credentials.json
        script_dir = os.path.dirname(os.path.abspath(__file__))
        creds_path = os.path.join(script_dir, 'credentials.json')
        
        if not os.path.exists(creds_path):
            messagebox.showerror("Error", 
                f"credentials.json not found at:\n{creds_path}\n\n"
                "Download from Google Cloud Console and save in same folder.")
            return
        
        # Delete old token to force re-auth
        token_path = os.path.join(script_dir, 'token.pickle')
        if os.path.exists(token_path):
            os.remove(token_path)
            self.log("Removed old token - re-authenticating with correct scope")
        
        # Fresh authentication with new scope
        try:
            flow = InstalledAppFlow.from_client_secrets_file(creds_path, SCOPES)
            creds = flow.run_local_server(port=0)
            
            with open(token_path, 'wb') as token:
                pickle.dump(creds, token)
            
            self.service = build('gmail', 'v1', credentials=creds)
            self.status_label.config(text="Status: Authenticated")
            self.auth_btn.config(text="✅ Authenticated")
            self.log("✅ Authenticated with full permissions")
            self.update_stats()
            
        except Exception as e:
            self.log(f"Auth error: {e}")
            messagebox.showerror("Error", f"Authentication failed: {e}")
    
    def update_stats(self):
        if not self.service:
            return
        
        try:
            categories = {
                '📧 Inbox': 'in:inbox',
                '📥 Unread': 'is:unread',
                '🎯 Promotions': 'category:promotions', 
                '👥 Social': 'category:social',
                '📢 Updates': 'category:updates',
                '🗑️ Spam': 'in:spam'
            }
            
            stats = []
            for name, query in categories.items():
                result = self.service.users().messages().list(
                    userId='me', q=query, maxResults=1).execute()
                count = result.get('resultSizeEstimate', 0)
                stats.append(f"{name}: {count}")
            
            self.stats_text.config(state='normal')
            self.stats_text.delete(1.0, tk.END)
            self.stats_text.insert(1.0, "\n".join(stats))
            self.stats_text.config(state='disabled')
            
        except Exception as e:
            self.log(f"Stats error: {e}")
    
    def delete_emails(self, query, label):
        """Generic function to delete emails matching query"""
        if not self.service:
            messagebox.showwarning("Not Authenticated", "Authenticate first")
            return
        
        days = int(self.days_var.get())
        
        confirm = messagebox.askyesno("⚠️  CONFIRM DELETE", 
            f"PERMANENTLY DELETE ALL {label} emails older than {days} days?\n\n"
            "This action CANNOT BE UNDONE!")
        
        if not confirm:
            return
        
        try:
            full_query = f"{query} older_than:{days}d"
            self.log(f"Deleting {label} ({full_query})...")
            
            total = 0
            page_token = None
            
            while True:
                # Get batch
                result = self.service.users().messages().list(
                    userId='me', q=full_query, maxResults=100,
                    pageToken=page_token).execute()
                
                messages = result.get('messages', [])
                if not messages:
                    break
                
                # Delete each
                for msg in messages:
                    try:
                        self.service.users().messages().delete(
                            userId='me', id=msg['id']).execute()
                        total += 1
                        
                        # Update log every 10 emails
                        if total % 10 == 0:
                            self.log(f"Deleted {total} so far...")
                            self.root.update()
                        
                    except Exception as e:
                        self.log(f"Failed one: {str(e)[:50]}")
                
                self.log(f"Batch deleted {len(messages)} {label}")
                
                # Next page
                page_token = result.get('nextPageToken')
                if not page_token:
                    break
            
            messagebox.showinfo("Done", f"✅ Deleted {total} {label} emails")
            self.update_stats()
            
        except Exception as e:
            messagebox.showerror("Error", f"Delete failed: {e}")
            self.log(f"Delete error: {e}")
    
    def delete_promotions(self):
        """Delete promotional emails"""
        queries = ['category:promotions', 'category:social', 'category:updates']
        total_deleted = 0
        
        for query in queries:
            days = int(self.days_var.get())
            full_query = f"{query} older_than:{days}d"
            
            if not messagebox.askyesno("Confirm", 
                f"Delete {query} emails older than {days} days?"):
                continue
            
            try:
                self.log(f"Deleting {query}...")
                result = self.service.users().messages().list(
                    userId='me', q=full_query, maxResults=500).execute()
                
                messages = result.get('messages', [])
                if messages:
                    for msg in messages:
                        self.service.users().messages().delete(
                            userId='me', id=msg['id']).execute()
                        total_deleted += 1
                    
                    self.log(f"Deleted {len(messages)} from {query}")
                
            except Exception as e:
                self.log(f"Error deleting {query}: {e}")
        
        if total_deleted > 0:
            messagebox.showinfo("Done", f"✅ Deleted {total_deleted} promotional emails")
        self.update_stats()
    
    def delete_spam(self):
        """Delete spam emails"""
        self.delete_emails("in:spam", "spam")
    
    def inbox_zero(self):
        """Archive everything in inbox except starred"""
        if not self.service:
            messagebox.showwarning("Not Authenticated", "Authenticate first")
            return
        
        if not messagebox.askyesno("Archive Inbox", 
            "Archive ALL emails from inbox? (Except starred)\n"
            "This moves them out of inbox but keeps them in Gmail."):
            return
        
        try:
            result = self.service.users().messages().list(
                userId='me', q='in:inbox -is:starred', maxResults=500).execute()
            
            messages = result.get('messages', [])
            if messages:
                self.service.users().messages().batchModify(
                    userId='me', 
                    ids=[msg['id'] for msg in messages],
                    body={'removeLabelIds': ['INBOX']}).execute()
                
                self.log(f"✅ Archived {len(messages)} emails")
                messagebox.showinfo("Done", f"Archived {len(messages)} emails")
                self.update_stats()
            else:
                messagebox.showinfo("Done", "Inbox is already empty!")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed: {e}")
            self.log(f"Inbox zero error: {e}")
    
    def run(self):
        self.root.mainloop()

if __name__ == "__main__":
    app = GmailCleaner()
    app.run()

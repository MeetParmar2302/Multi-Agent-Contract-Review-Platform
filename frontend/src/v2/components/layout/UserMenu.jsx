import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ChevronDown, LogOut } from "lucide-react";
import { useAuth } from "../../../lib/auth";
import { Avatar, AvatarFallback } from "../ui/avatar";
import { Button } from "../ui/button";
import ConfirmDialog from "../ui/confirm-dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "../ui/dropdown-menu";
import { cn } from "../../lib/cn";

export default function UserMenu({ className }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [signOutOpen, setSignOutOpen] = useState(false);
  const initial = (user?.company_name || "U").slice(0, 1).toUpperCase();

  const handleSignOut = () => {
    logout();
    setSignOutOpen(false);
    navigate("/");
  };

  return (
    <>
      <ConfirmDialog
        open={signOutOpen}
        onOpenChange={setSignOutOpen}
        title="Sign out?"
        description="You'll need to sign in again to access your workspace and contract reviews."
        confirmLabel="Sign out"
        onConfirm={handleSignOut}
      />
      <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          className={cn(
            "h-9 gap-2 rounded-full pl-1 pr-2.5 hover:bg-muted/70 data-[state=open]:bg-muted/70",
            className
          )}
        >
          <Avatar className="h-7 w-7">
            <AvatarFallback className="text-[10px] font-semibold bg-primary/15 text-primary">
              {initial}
            </AvatarFallback>
          </Avatar>
          <span className="hidden md:inline max-w-[120px] truncate text-xs font-medium text-foreground/90">
            {user?.company_name || "Account"}
          </span>
          <ChevronDown className="h-3.5 w-3.5 text-muted-foreground hidden md:block" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-56">
        <DropdownMenuLabel className="font-normal py-2">
          <p className="text-sm font-medium text-foreground truncate">{user?.company_name}</p>
          <p className="text-[11px] font-normal text-muted-foreground mt-0.5">Signed in</p>
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem destructive onSelect={() => setSignOutOpen(true)}>
          <LogOut className="h-4 w-4" />
          Sign out
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
    </>
  );
}

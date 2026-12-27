#include <stdio.h>

int main()
{
   int cp, sp;
    printf("Enter CP number\n");
    scanf("%d", &cp);
    printf("Enter SP number\n");
    scanf("%d", &sp);
    
   
    if (cp < sp)
    {
       printf("profit\n");
    }
    else if (cp > sp)
    {
        printf("loss\n");
    }
    else{
        printf("NO profit no loss\n");
    }

    return 0;
}
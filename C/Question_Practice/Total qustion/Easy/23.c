#include <stdio.h>

int main()
{
    int a;
    printf("Ente your number : \n");
    scanf("%d", &a);
    if (a<0)
    {
        printf("The number is Negative \n");
    }
    else if (a==0)
    {
        printf("The number is ZERO\n");
    }
    else
        printf("The number is positive \n");
    
    

    return 0;
}
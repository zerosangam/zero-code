#include <stdio.h>

int main()
{
    int a;
    printf("Ente first number : \n");
    scanf("%d", &a);
    int b;
    printf("Ente second number : \n");
    scanf("%d", &b);

    if (a>b)
    {
        printf("%d is a big Number :\n",a);
    }
    else if (a==b)
    {
        printf("Give numver is a Equal \n");
    }
    else
        {
            printf("%d is a big Nummber\n",b);
        }
    
    
    return 0;
}